#!/usr/bin/env bash
set -euo pipefail

manifest=$1
evidence=$2
image=$3
scenario=${4:-pod-loss}
case "$scenario" in
  pod-loss) cluster=inference-cpu-admission ;;
  worker-loss) cluster=inference-cpu-workers ;;
  *) echo "Unknown rehearsal scenario." >&2; exit 2 ;;
esac
namespace=gpu-rehearsal
if [[ "$(kubectl config current-context)" != "kind-$cluster" ]] ||
   [[ "$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')" != https://127.0.0.1:* ]]; then
  echo "This check requires the disposable local kind cluster." >&2
  exit 1
fi

kind load docker-image "$image" --name "$cluster"
kubectl create namespace other-client
kubectl -n "$namespace" create configmap protocol-fixture \
  --from-file=rehearsal/protocol_fixture.py --from-file=evaluation/bilingual-holdout-v1.json
kubectl -n approved-client create configmap release-evaluation \
  --from-file=rehearsal/evaluate.py --from-file=rehearsal/release_gate.py \
  --from-file=rehearsal/rollout_probe.py \
  --from-file=evaluation/bilingual-holdout-v1.json
gateway_token="$(openssl rand -hex 24)"
kubectl -n "$namespace" create secret generic admission-fixture-secret \
  --from-literal=gateway-token="$gateway_token" \
  --from-literal=upstream-token="$(openssl rand -hex 24)"

# Keep the gateway, Service and NetworkPolicy from the GPU rehearsal.
# Replace the serving sidecar and its model volumes with a CPU protocol fixture.
python3 - "$manifest" "$image" "$RUNNER_TEMP/cpu-fixture-workload.json" "$RUNNER_TEMP/fixture-policy.json" "$scenario" <<'PY'
import json
import sys
from pathlib import Path

source, image, workload_path, policy_path, scenario = sys.argv[1:]
deployment, service, policy = json.loads(Path(source).read_text())["items"]
pod = deployment["spec"]["template"]["spec"]
gateway, serving = pod["containers"]
if scenario == "worker-loss":
    deployment["spec"]["replicas"] = 2
    pod["nodeSelector"] = {"rehearsal-role": "serving"}
    placement = {"labelSelector": deployment["spec"]["selector"], "topologyKey": "kubernetes.io/hostname"}
    pod["affinity"] = {"podAntiAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [placement]}}
gateway.update(image=image, imagePullPolicy="Never")
if scenario == "pod-loss":
    gateway.update(command=["python", "-m", "uvicorn", "rehearsal.trace_gateway:create_app", "--factory",
                            "--host", "0.0.0.0", "--port", "8000"], args=[])
    gateway.setdefault("env", []).append({"name":"REHEARSAL_CORRELATION", "value":"1"})
serving.update(
    image=image, imagePullPolicy="Never",
    command=["python", "-m", "uvicorn", "protocol_fixture:app", "--host", "127.0.0.1", "--port", "8001"],
    args=[], env=[{"name": "FIXTURE_DATASET", "value": "/app/bilingual-holdout-v1.json"},
                  {"name": "FIXTURE_HOLD_ORIGIN", "value": "original"}],
    resources={"requests": {"cpu": "50m", "memory": "128Mi"}, "limits": {"memory": "512Mi"}},
    volumeMounts=[{"name": "fixture", "mountPath": "/app/protocol_fixture.py",
                   "subPath": "protocol_fixture.py", "readOnly": True},
                  {"name": "fixture", "mountPath": "/app/bilingual-holdout-v1.json",
                   "subPath": "bilingual-holdout-v1.json", "readOnly": True}],
)
if scenario == "pod-loss":
    serving["env"].append({"name":"REHEARSAL_CORRELATION", "value":"1"})
pod["volumes"] = [{"name": "fixture", "configMap": {"name": "protocol-fixture"}}]
Path(workload_path).write_text(json.dumps({"apiVersion": "v1", "kind": "List", "items": [deployment, service]}))
Path(policy_path).write_text(json.dumps(policy))
PY
kubectl apply -f "$RUNNER_TEMP/cpu-fixture-workload.json"
kubectl -n "$namespace" rollout status deployment/private-inference --timeout=90s

client() {
  local ns=$1 name=$2 label=$3
  local -a env_flags=()
  if [[ "$name" == allowed || "$name" == evaluator ]]; then
    local overrides='{"apiVersion":"v1","spec":{"containers":[{"name":"$CLIENT_CONTAINER","volumeMounts":[{"name":"release-evaluation","mountPath":"/app/kind-data","readOnly":true}]}],"volumes":[{"name":"release-evaluation","configMap":{"name":"release-evaluation","items":[{"key":"evaluate.py","path":"rehearsal/evaluate.py"},{"key":"release_gate.py","path":"rehearsal/release_gate.py"},{"key":"rollout_probe.py","path":"rehearsal/rollout_probe.py"},{"key":"bilingual-holdout-v1.json","path":"evaluation/bilingual-holdout-v1.json"}]}}]}}'
    if [[ "$scenario" == worker-loss ]]; then
      overrides="$(python3 -c '
import json
import sys

obj = json.loads(sys.argv[1])
obj["spec"]["nodeSelector"] = {"rehearsal-role": "client"}
obj["spec"]["tolerations"] = [{"key": "node-role.kubernetes.io/control-plane",
                              "operator": "Exists", "effect": "NoSchedule"}]
print(json.dumps(obj))
' "$overrides")"
    fi
    env_flags+=("--env=LOCAL_GATEWAY_TOKEN=$gateway_token" --override-type=strategic
      "--overrides=${overrides/\$CLIENT_CONTAINER/$name}")
  fi
  local labels="private-inference-client=$label"
  if [[ "$name" == evaluator ]]; then labels+=",private-inference-evaluator=true"; fi
  kubectl -n "$ns" run "$name" --image="$image" --image-pull-policy=Never --restart=Never \
    --labels="$labels" "${env_flags[@]}" --command -- python -c 'import time; time.sleep(480)'
  kubectl -n "$ns" wait --for=condition=Ready "pod/$name" --timeout=45s
}
client approved-client allowed approved
client approved-client denied-label other
client other-client denied-namespace approved

kubectl -n approved-client run egress-witness --image="$image" --image-pull-policy=Never --restart=Never \
  --command -- python -m http.server 8002 --bind 0.0.0.0 --directory /tmp
kubectl -n approved-client wait --for=condition=Ready pod/egress-witness --timeout=45s
service_ip="$(kubectl -n "$namespace" get service private-inference -o jsonpath='{.spec.clusterIP}')"
gateway_pod="$(kubectl -n "$namespace" get pod -l app=private-inference -o jsonpath='{.items[0].metadata.name}')"
gateway_ip="$(kubectl -n "$namespace" get "pod/$gateway_pod" -o jsonpath='{.status.podIP}')"
witness_ip="$(kubectl -n approved-client get pod egress-witness -o jsonpath='{.status.podIP}')"
test -n "$service_ip" && test -n "$gateway_ip" && test -n "$witness_ip"

probe() {
  local scenario=$1 expected=$2 ns=$3 pod=$4 host=$5 port=$6
  local result
  for attempt in {1..12}; do
    result="$(kubectl -n "$ns" exec "$pod" -- python -c '
import socket
import sys

try:
    with socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=1):
        print("reachable")
except OSError:
    print("unreachable")
' "$host" "$port")"
    if [[ "$result" == "$expected" ]]; then
      printf '%s\t%s\n' "$scenario" "$result" | tee -a "$evidence"
      return
    fi
    sleep 1
  done
  printf '%s expected %s, got %s\n' "$scenario" "$expected" "$result" >&2
  return 1
}

printf 'check\tobserved_tcp_result\n' > "$evidence"
probe baseline-approved reachable approved-client allowed "$service_ip" 8000
probe baseline-wrong-label reachable approved-client denied-label "$service_ip" 8000
probe baseline-wrong-namespace reachable other-client denied-namespace "$service_ip" 8000
probe baseline-gateway-egress reachable "$namespace" "$gateway_pod" "$witness_ip" 8002
kubectl apply -f "$RUNNER_TEMP/fixture-policy.json"
probe policy-wrong-label unreachable approved-client denied-label "$service_ip" 8000
probe policy-wrong-namespace unreachable other-client denied-namespace "$service_ip" 8000
probe policy-approved reachable approved-client allowed "$service_ip" 8000
probe policy-gateway-egress unreachable "$namespace" "$gateway_pod" "$witness_ip" 8002
probe policy-serving-port unreachable approved-client allowed "$gateway_ip" 8001

# Evaluate the full suite from the same approved client that passed NetworkPolicy.
release_dir="$(dirname "$evidence")"
deployment=deployment/private-inference

observe_release() {
  local stage=$1 host=${2:-$service_ip} caller=${3:-allowed}
  local observation_status=0
  kubectl -n approved-client exec -i "$caller" -- python - "$host" "$stage" "$GITHUB_SHA" "$scenario" <<'PY' > "$release_dir/release-$stage.json" || observation_status=$?
import asyncio
import json
import os
import sys

import httpx

sys.path.insert(0, "/app/kind-data")
from rehearsal.evaluate import DATASETS, evaluate
from rehearsal.release_gate import assess
from rehearsal.trace_gateway import instrument_probe_requests

host, stage, revision, scenario = sys.argv[1:]
dataset = DATASETS["bilingual-holdout-v1"]
environment = "protocol-fixture"
budget = 16
endpoint = "/v1/chat/completions"


async def observe():
    async with httpx.AsyncClient(base_url=f"http://{host}:8000", trust_env=False, timeout=5) as client:
        payload = {"model": "local-test", "messages": [{"role": "user", "content": "Fixture auth check"}]}
        denied = await client.post(endpoint, json=payload)
        assert denied.status_code == 401, denied.status_code
        client.headers["Authorization"] = "Bearer " + os.environ["LOCAL_GATEWAY_TOKEN"]
        diagnostics = [] if scenario == "pod-loss" else None
        if diagnostics is not None:
            instrument_probe_requests(client, diagnostics)
        report = await evaluate(
            client, label=stage, revision=revision, environment=environment,
            dataset_path=dataset, max_output_tokens=budget,
        )
        if diagnostics is not None:
            assert len(diagnostics) == len(report["cases"])
            for case, diagnostic in zip(report["cases"], diagnostics):
                case["diagnostic"] = diagnostic
    gate = assess(
        report, dataset_path=dataset, revision=revision, environment=environment,
        max_output_tokens=budget, minima={"en": "1", "ar": "1"},
    )
    return {"stage": stage, "unauthenticated_http_status": denied.status_code,
            "report": report, "gate": gate}


print(json.dumps(asyncio.run(observe()), indent=2))
PY
  # Preserve the currently serving Pod before the next replacement removes it.
  # Capture is diagnostic: never mask the evaluator's original exit status.
  if [[ "$scenario" == pod-loss ]]; then
    case "$stage" in
      stable|candidate|rollback)
        bash rehearsal/collect_correlation.sh "$release_dir/replacement-$stage-correlation" \
          || echo "Replacement correlation capture incomplete for $stage." >&2
        ;;
      promotion-preflight|promotion-live|promotion-restored|\
      stream-promotion|stream-switchback|after-retirement|before-pod-loss|after-pod-loss)
        # Retain this stage before a failed gate triggers route restoration/teardown.
        # Collection is read-only and cannot change the observation or gate result.
        if (( observation_status != 0 )) || [[ "$(read_decision "$stage")" != allow ]]; then
          bash rehearsal/collect_correlation.sh "$release_dir/release-$stage-correlation" \
            || echo "Release correlation capture incomplete for $stage." >&2
        fi
        ;;
    esac
  fi
  return "$observation_status"
}

read_decision() {
  python3 - "$release_dir/release-$1.json" <<'PY'
import json
import sys
from pathlib import Path

decision = json.loads(Path(sys.argv[1]).read_text())["gate"]["decision"]
if decision not in {"allow", "block"}:
    raise ValueError("Unexpected release decision.")
print(decision)
PY
}

phase_file=/tmp/kind-release-phases.json
ready_file=/tmp/kind-release-sampler-ready

mark_phase() {
  kubectl -n approved-client exec -i allowed -- python - "$phase_file" "$1" <<'PY'
import json
import sys
import time
from pathlib import Path

path, phase = Path(sys.argv[1]), sys.argv[2]
phases = json.loads(path.read_text()) if path.exists() else {}
phases[phase] = time.monotonic()
temporary = path.with_suffix(".tmp")
temporary.write_text(json.dumps(phases))
temporary.replace(path)
PY
}

observe_release stable
test "$(read_decision stable)" = allow
stable_revision="$(kubectl -n "$namespace" get "$deployment" -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}')"
[[ "$stable_revision" =~ ^[1-9][0-9]*$ ]]

start_sampler() {
  kubectl -n approved-client exec allowed -- env PYTHONPATH=/app/kind-data \
    python -m rehearsal.rollout_probe "$service_ip" "$phase_file" "$ready_file" --scenario "$1" --workers "${3:-1}" \
    > "$2" &
  sampler_pid=$!
  trap 'kill "$sampler_pid" 2>/dev/null || true' EXIT
  sampler_ready=false
  for attempt in {1..30}; do
    if kubectl -n approved-client exec allowed -- test -f "$ready_file" 2>/dev/null; then
      sampler_ready=true
      break
    fi
    kill -0 "$sampler_pid"
    sleep 0.25
  done
  test "$sampler_ready" = true
}

stop_sampler() {
  mark_phase finished
  wait "$sampler_pid"
  trap - EXIT
}

if [[ "$scenario" == worker-loss ]]; then
  source rehearsal/kind_worker_loss.sh
  exit 0
fi

mark_phase stable
start_sampler replacement "$release_dir/rollout-client-observations.json"

mark_phase candidate_requested
kubectl -n "$namespace" set env "$deployment" --containers=vllm FIXTURE_FAULT=arabic-citation
candidate_decision=invalid
if kubectl -n "$namespace" rollout status "$deployment" --timeout=90s && observe_release candidate; then
  candidate_decision="$(read_decision candidate)" || candidate_decision=invalid
fi
if [[ "$candidate_decision" != allow ]]; then
  mark_phase rollback_requested || echo "Could not record the rollback timing marker." >&2
  kubectl -n "$namespace" rollout undo "$deployment" --to-revision="$stable_revision"
  kubectl -n "$namespace" rollout status "$deployment" --timeout=90s
  observe_release rollback
  test "$(read_decision rollback)" = allow
fi
test "$candidate_decision" = block
stop_sampler

python3 - "$release_dir" <<'PY' | tee "$release_dir/fixture-rollout-checks.tsv"
import json
import sys
from pathlib import Path

directory = Path(sys.argv[1])
print("stage\tenglish_exact\tarabic_exact\tunauthenticated_http_status\tdecision")
for stage, expected_arabic in (("stable", 12), ("candidate", 11), ("rollback", 12)):
    audit = json.loads((directory / f"release-{stage}.json").read_text())
    gate = audit["gate"]
    en, ar = (gate["by_language"][language] for language in ("en", "ar"))
    assert en["attempted"] == en["completed"] == en["matched"] == 12
    assert ar["attempted"] == ar["completed"] == 12 and ar["matched"] == expected_arabic
    assert audit["unauthenticated_http_status"] == 401
    failures = [case["id"] for case in audit["report"]["cases"] if not case["exact_match"]]
    assert failures == (["holdout-source-01-ar"] if stage == "candidate" else [])
    print(f"{stage}\t{en['matched']}/12\t{ar['matched']}/12\t401\t{gate['decision']}")
PY

# Evaluate an isolated candidate while continuously probing the unchanged stable Service.
client approved-client evaluator approved
phase_file=/tmp/kind-isolated-phases.json
ready_file=/tmp/kind-isolated-sampler-ready
candidate=private-inference-candidate

python3 - "$RUNNER_TEMP" "$candidate" <<'PY'
import json
import sys
from pathlib import Path

workdir, candidate = Path(sys.argv[1]), sys.argv[2]
workload = json.loads((workdir / "cpu-fixture-workload.json").read_text())
deployment, service = workload["items"]
policy = json.loads((workdir / "fixture-policy.json").read_text())
for obj in (deployment, service, policy):
    obj["metadata"]["name"] = candidate
labels = {"app": candidate}
deployment["spec"]["selector"]["matchLabels"] = labels
deployment["spec"]["template"]["metadata"]["labels"] = labels
service["spec"]["selector"] = labels
policy["spec"]["podSelector"]["matchLabels"] = labels
caller, = policy["spec"]["ingress"][0]["from"]
caller["podSelector"]["matchLabels"]["private-inference-evaluator"] = "true"
serving = next(container for container in deployment["spec"]["template"]["spec"]["containers"]
               if container["name"] == "vllm")
hold_origin, = (entry for entry in serving["env"] if entry["name"] == "FIXTURE_HOLD_ORIGIN")
hold_origin["value"] = "candidate"
(workdir / "healthy-candidate-workload.json").write_text(json.dumps(workload))
serving["env"].append({"name": "FIXTURE_FAULT", "value": "arabic-citation"})
(workdir / "isolated-candidate-workload.json").write_text(json.dumps(workload))
(workdir / "isolated-candidate-policy.json").write_text(json.dumps(policy))
PY

snapshot_route() {
  local service=$1 stage=$2 backing_deployment=${3:-$1}
  local config revision
  config="$(kubectl -n "$namespace" get service "$service" -o json)"
  revision="$(kubectl -n "$namespace" get deployment "$backing_deployment" -o jsonpath='{.metadata.annotations.deployment\.kubernetes\.io/revision}')"
  kubectl -n "$namespace" get endpointslice -l "kubernetes.io/service-name=$service" -o json |
    python3 -c '
import json
import sys

service = json.loads(sys.argv[1])
endpoints = [endpoint for item in json.load(sys.stdin)["items"] for endpoint in item["endpoints"]]
ready = [endpoint["targetRef"]["uid"] for endpoint in endpoints if endpoint["conditions"].get("ready") is True]
assert len(ready) == 1
print(json.dumps({"service_uid": service["metadata"]["uid"], "selector": service["spec"]["selector"],
                  "deployment_revision": sys.argv[2], "ready_pod_uid": ready[0]}, indent=2))
' "$config" "$revision" > "$release_dir/route-$stage.json"
}

snapshot_route private-inference stable-before
bash rehearsal/collect_network_counters.sh > "$release_dir/network-counters-before.jsonl" || true
mark_phase stable
start_sampler isolated "$release_dir/isolated-stable-observations.json"
mark_phase candidate_requested
kubectl apply -f "$RUNNER_TEMP/isolated-candidate-policy.json"
kubectl apply -f "$RUNNER_TEMP/isolated-candidate-workload.json"
kubectl -n "$namespace" rollout status "deployment/$candidate" --timeout=90s
candidate_ip="$(kubectl -n "$namespace" get service "$candidate" -o jsonpath='{.spec.clusterIP}')"
test -n "$candidate_ip"
probe isolated-evaluator reachable approved-client evaluator "$candidate_ip" 8000
probe isolated-regular-client unreachable approved-client allowed "$candidate_ip" 8000
probe isolated-wrong-namespace unreachable other-client denied-namespace "$candidate_ip" 8000
snapshot_route "$candidate" isolated-candidate
snapshot_route private-inference stable-during

observe_release isolated-candidate "$candidate_ip" evaluator
test "$(read_decision isolated-candidate)" = block
mark_phase candidate_rejected
kubectl delete -f "$RUNNER_TEMP/isolated-candidate-workload.json" --timeout=60s
kubectl delete -f "$RUNNER_TEMP/isolated-candidate-policy.json"
snapshot_route private-inference stable-after
observe_release isolated-stable
test "$(read_decision isolated-stable)" = allow
stop_sampler
bash rehearsal/collect_network_counters.sh > "$release_dir/network-counters-after.jsonl" || true
python -m rehearsal.network_counters compare "$release_dir/network-counters-before.jsonl" \
  "$release_dir/network-counters-after.jsonl" | tee "$release_dir/network-counter-deltas.json" || true

bash rehearsal/collect_correlation.sh "$release_dir/isolated-correlation" || echo "Correlation capture incomplete" >&2

python3 - "$release_dir" <<'PY' | tee "$release_dir/isolated-release-summary.json"
import json
import sys
from pathlib import Path

directory = Path(sys.argv[1])
def load(name):
    return json.loads((directory / f"{name}.json").read_text())

before = load("route-stable-before")
during = load("route-stable-during")
after = load("route-stable-after")
candidate = load("route-isolated-candidate")
assert before == during == after
assert candidate["selector"] != before["selector"]
assert candidate["ready_pod_uid"] != before["ready_pod_uid"]
assert candidate["service_uid"] != before["service_uid"]
gate = load("release-isolated-candidate")
assert [row["id"] for row in gate["report"]["cases"] if not row["exact_match"]] == ["holdout-source-01-ar"]
assert all(row["attempted"] == row["completed"] == 12 for row in gate["gate"]["by_language"].values())
assert gate["gate"]["decision"] == "block"
caller = load("isolated-stable-observations")
summary = caller["summary"]
assert summary["correct_pairs"] == summary["sample_pairs"] > 0
start = caller["phase_elapsed_seconds"]["candidate_requested"]
end = caller["phase_elapsed_seconds"]["candidate_rejected"]
during_evaluation = sum(start <= pair["started_seconds"] and pair["completed_seconds"] <= end
                        for pair in caller["samples"])
assert during_evaluation > 0
print(json.dumps({
    "candidate_decision": "block", "stable_route_unchanged": True,
    "stable_pod_unchanged": True, "stable_probe_pairs_during_candidate": during_evaluation,
    "stable_caller": summary,
}, indent=2))
PY

# Promote a healthy candidate and rehearse restoring the original route with both pods live.
stable_service=private-inference
kubectl apply -f "$RUNNER_TEMP/isolated-candidate-policy.json"
kubectl apply -f "$RUNNER_TEMP/healthy-candidate-workload.json"
kubectl -n "$namespace" rollout status "deployment/$candidate" --timeout=90s
candidate_ip="$(kubectl -n "$namespace" get service "$candidate" -o jsonpath='{.spec.clusterIP}')"
probe promotion-evaluator reachable approved-client evaluator "$candidate_ip" 8000
probe promotion-regular-client-before-gate unreachable approved-client allowed "$candidate_ip" 8000
snapshot_route "$stable_service" promotion-origin
snapshot_route "$candidate" promotion-candidate
observe_release promotion-preflight "$candidate_ip" evaluator
test "$(read_decision promotion-preflight)" = allow

# Withdraw the evaluation Service before admitting normal callers to the candidate pods.
kubectl -n "$namespace" delete service "$candidate" --wait
kubectl -n "$namespace" patch networkpolicy "$candidate" --type=json -p '[
  {"op":"test","path":"/spec/ingress/0/from/0/podSelector/matchLabels/private-inference-evaluator","value":"true"},
  {"op":"remove","path":"/spec/ingress/0/from/0/podSelector/matchLabels/private-inference-evaluator"}
]'

retarget_service() {
  local previous=$1 next=$2 patch
  patch="$(python3 -c '
import json
import sys

previous, next_app = sys.argv[1:]
path = "/spec/selector"
print(json.dumps([{"op": "test", "path": path, "value": {"app": previous}},
                  {"op": "replace", "path": path, "value": {"app": next_app}}]))
' "$previous" "$next")"
  kubectl -n "$namespace" patch service "$stable_service" --type=json -p "$patch"
}

wait_for_service_pod() {
  local expected_uid=$1 expected_count=${2:-} ready_uids observed_count
  for attempt in {1..30}; do
    ready_uids="$(kubectl -n "$namespace" get endpointslice \
      -l "kubernetes.io/service-name=$stable_service" \
      -o jsonpath='{range .items[*].endpoints[?(@.conditions.ready==true)]}{.targetRef.uid}{" "}{end}')"
    if [[ "$ready_uids" == "$expected_uid " ]]; then
      if [[ -z "$expected_count" ]]; then return; fi
      if observed_count="$(kubectl -n approved-client exec allowed -- python -c '
import json
import os
import sys
from urllib.request import ProxyHandler, Request, build_opener

request = Request(f"http://{sys.argv[1]}:8000/metrics", headers={
    "Authorization": "Bearer " + os.environ["LOCAL_GATEWAY_TOKEN"],
})
with build_opener(ProxyHandler({})).open(request, timeout=1) as response:
    print(json.load(response)["outcomes"].get("completed", 0))
' "$service_ip" 2>/dev/null)" && [[ "$observed_count" == "$expected_count" ]]; then
        return
      fi
    fi
    sleep 0.25
  done
  echo "The stable Service did not converge to one expected pod." >&2
  return 1
}

stage_uid() {
  python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["ready_pod_uid"])' "$release_dir/route-$1.json"
}

gateway_metrics() {
  kubectl -n "$namespace" --request-timeout=6s exec "${2:-deployment/$1}" -c gateway -- python -c '
import json
import os
from urllib.request import Request, urlopen

request = Request("http://127.0.0.1:8000/metrics", headers={
    "Authorization": "Bearer " + os.environ["LOCAL_GATEWAY_TOKEN"],
})
with urlopen(request, timeout=3) as response:
    print(json.dumps(json.load(response)))
'
}

snapshot_completion_counts() {
  local stage=$1 app
  for app in "$stable_service" "$candidate"; do
    gateway_metrics "$app" | python3 -c 'import json, sys; print(json.load(sys.stdin)["outcomes"].get("completed", 0))' \
      > "$release_dir/completions-$stage-$app.txt"
  done
}

restore_route_on_exit() {
  local selected
  selected="$(kubectl -n "$namespace" get service "$stable_service" -o jsonpath='{.spec.selector.app}')" || return
  if [[ "$selected" == "$candidate" ]]; then retarget_service "$candidate" "$stable_service"; fi
}

original_uid="$(stage_uid promotion-origin)"
candidate_uid="$(stage_uid promotion-candidate)"
test "$original_uid" != "$candidate_uid"
snapshot_completion_counts before
original_count="$(< "$release_dir/completions-before-$stable_service.txt")"
candidate_count="$(< "$release_dir/completions-before-$candidate.txt")"
test "$original_count" != "$candidate_count"
trap restore_route_on_exit EXIT

retarget_service "$stable_service" "$candidate"
wait_for_service_pod "$candidate_uid" "$candidate_count"
snapshot_route "$stable_service" promotion-live "$candidate"
observe_release promotion-live
test "$(read_decision promotion-live)" = allow
snapshot_completion_counts promoted

retarget_service "$candidate" "$stable_service"
wait_for_service_pod "$original_uid" "$original_count"
snapshot_route "$stable_service" promotion-restored
observe_release promotion-restored
test "$(read_decision promotion-restored)" = allow
snapshot_completion_counts restored
trap - EXIT

# Repeat the switch with two concurrent callers after verifying per-pod routing above.
phase_file=/tmp/kind-promotion-phases.json
ready_file=/tmp/kind-promotion-sampler-ready
mark_phase stable
start_sampler promotion "$release_dir/promotion-caller-observations.json" 2
trap 'kill "$sampler_pid" 2>/dev/null || true; restore_route_on_exit' EXIT
sleep 5

mark_phase promotion_requested
retarget_service "$stable_service" "$candidate"
wait_for_service_pod "$candidate_uid"
snapshot_route "$stable_service" continuity-promoted "$candidate"
mark_phase promotion_converged
sleep 5

mark_phase switchback_requested
retarget_service "$candidate" "$stable_service"
wait_for_service_pod "$original_uid"
snapshot_route "$stable_service" continuity-restored
mark_phase switchback_converged
sleep 5
stop_sampler
snapshot_completion_counts concurrent
bash rehearsal/collect_correlation.sh "$release_dir/promotion-correlation" || echo "Promotion correlation capture incomplete" >&2

# Check a request admitted before each selector switch while verifying fresh traffic on the new route.
start_held_stream() {
  local stage=$1 origin=$2 mode=${3:-complete}
  kubectl -n approved-client exec -i allowed -- python - "$service_ip" "$origin" "$ready_file" "$phase_file" "$mode" \
    <<'PY' > "$release_dir/held-stream-$stage.json" &
import asyncio
import json
import os
import sys
import time
from pathlib import Path

import httpx

from platform_local.vllm_backend import event_data

host, expected, ready_path, phase_path, mode = sys.argv[1:]
payload = {"model": "local-test", "messages": [{"role": "user", "content": "Fixture: hold stream until release"}],
           "stream": True}


async def run():
    observations = []
    transport_interrupted = False
    try:
        async with asyncio.timeout(23):
            async with httpx.AsyncClient(
                base_url=f"http://{host}:8000", trust_env=False, timeout=22,
                headers={"Authorization": "Bearer " + os.environ["LOCAL_GATEWAY_TOKEN"]},
            ) as client:
                async with client.stream("POST", "/v1/chat/completions", json=payload) as response:
                    response.raise_for_status()
                    async for raw in event_data(response):
                        event = json.loads(raw)
                        observations.append({"at": time.monotonic(), "event": event})
                        if len(observations) == 1:
                            assert event["type"] == "delta" and event["delta"] == f"begin:{expected}"
                            Path(ready_path).touch()
    except (httpx.NetworkError, httpx.RemoteProtocolError):
        if mode != "interrupt":
            raise
        transport_interrupted = True
    ended = time.monotonic()
    events = [row["event"] for row in observations]
    kinds = [event["type"] for event in events]
    assert len({event["request_id"] for event in events}) == 1
    phases = json.loads(Path(phase_path).read_text())
    assert observations[0]["at"] < phases["switch_requested"] < phases["fresh_gate_passed"]
    if mode == "interrupt":
        assert kinds in (["delta"], ["delta", "backend_failure"]), kinds
        assert phases["fresh_gate_passed"] < phases["fault_requested"] < ended
        assert ended - observations[0]["at"] < 17.5, "The stream outlasted the pod-loss observation window."
        interruption = ("backend_failure" if kinds[-1] == "backend_failure" else
                        "transport_interrupted" if transport_interrupted else "eof_without_completion")
    else:
        assert kinds == ["delta", "delta", "completed"], kinds
        assert events[1]["delta"] == f"end:{expected}"
        assert phases["fresh_gate_passed"] < observations[1]["at"] <= observations[2]["at"]
        interruption = None
    first = observations[0]["at"]
    return {"stream_origin": expected, "interruption": interruption,
            "stream_end_seconds": round(ended - first, 4),
            "fault_requested_seconds": (round(phases["fault_requested"] - first, 4) if interruption else None),
            "events": [{"type": row["event"]["type"], "elapsed_seconds": round(row["at"] - first, 4),
                        **({"delta": row["event"]["delta"]} if row["event"]["type"] == "delta" else {})}
                       for row in observations],
            "switch_requested_seconds": round(phases["switch_requested"] - first, 4),
            "fresh_gate_passed_seconds": round(phases["fresh_gate_passed"] - first, 4)}


print(json.dumps(asyncio.run(run()), indent=2))
PY
  stream_pid=$!
}

wait_for_held_stream() {
  local observed=false attempt
  for attempt in {1..30}; do
    if kubectl -n approved-client exec allowed -- test -f "$ready_file" 2>/dev/null; then
      observed=true
      break
    fi
    kill -0 "$stream_pid"
    sleep 0.25
  done
  test "$observed" = true
}

exercise_held_stream() {
  local stage=$1 origin=$2 from=$3 to=$4 destination_uid=$5 previous=$6
  local destination_count
  phase_file="/tmp/kind-held-$stage-phases.json"
  ready_file="/tmp/kind-held-$stage-ready"
  mark_phase stable
  start_held_stream "$stage" "$origin"
  trap 'kill "$stream_pid" 2>/dev/null || true; restore_route_on_exit' EXIT
  wait_for_held_stream

  destination_count="$(< "$release_dir/completions-$previous-$to.txt")"
  mark_phase switch_requested
  retarget_service "$from" "$to"
  wait_for_service_pod "$destination_uid" "$destination_count"
  observe_release "stream-$stage"
  test "$(read_decision "stream-$stage")" = allow
  snapshot_route "$stable_service" "stream-$stage" "$to"
  mark_phase fresh_gate_passed
  if [[ "$stage" == switchback ]]; then
    gateway_metrics "$from" > "$release_dir/retiring-gateway-open-stream.json"
    python3 -c 'import json,sys; assert json.load(sys.stdin)["active"] == 1' \
      < "$release_dir/retiring-gateway-open-stream.json"
    mark_phase retiring_active_observed
  fi

  kubectl -n "$namespace" exec "deployment/$from" -c vllm -- \
    python -c 'from pathlib import Path; Path("/tmp/kind-resume-stream").touch()'
  wait "$stream_pid"
  if [[ "$stage" == switchback ]]; then mark_phase stream_completed; fi
  snapshot_completion_counts "stream-$stage"
  trap - EXIT
}

exercise_held_stream promotion original "$stable_service" "$candidate" "$candidate_uid" concurrent
exercise_held_stream switchback candidate "$candidate" "$stable_service" "$original_uid" stream-promotion

# Wait for the retired route's gateway to drain before asking Kubernetes to remove its pod.
retiring_uid="$(kubectl -n "$namespace" get pods -l "app=$candidate" -o jsonpath='{.items[*].metadata.uid}')"
test "$retiring_uid" = "$candidate_uid"
deadline=$((SECONDS + 15))
drained=false
while (( SECONDS < deadline )); do
  if gateway_metrics "$candidate" > "$release_dir/retiring-gateway-drained.json" &&
      python3 -c 'import json,sys; assert json.load(sys.stdin)["active"] == 0' \
        < "$release_dir/retiring-gateway-drained.json"; then
    drained=true
    break
  fi
  sleep 0.25
done
if [[ "$drained" != true ]]; then
  echo "The retiring gateway never reported zero active requests." >&2
  exit 1
fi
mark_phase drain_zero
test "$(kubectl -n "$namespace" get service "$stable_service" -o jsonpath='{.spec.selector.app}')" = "$stable_service"
mark_phase scale_requested
kubectl -n "$namespace" scale deployment "$candidate" --current-replicas=1 --replicas=0
deadline=$((SECONDS + 60))
while (( SECONDS < deadline )); do
  remaining="$(kubectl -n "$namespace" --request-timeout=6s get pods -l "app=$candidate" -o name)"
  if [[ -z "$remaining" ]]; then break; fi
  sleep 0.5
done
test -z "$remaining"
mark_phase pod_gone
kubectl -n "$namespace" get pods -l "app=$candidate" -o json > "$release_dir/retiring-pods-after-scale.json"
observe_release after-retirement
test "$(read_decision after-retirement)" = allow
snapshot_route "$stable_service" after-retirement
mark_phase post_retirement_gate_passed
kubectl -n approved-client exec allowed -- cat "$phase_file" > "$release_dir/retirement-markers.json"

# Recreate the candidate in the disposable cluster and inject loss before its next stream drains.
kubectl -n "$namespace" scale deployment "$candidate" --current-replicas=0 --replicas=1
kubectl -n "$namespace" rollout status "deployment/$candidate" --timeout=90s
fault_pod="$(kubectl -n "$namespace" get pods -l "app=$candidate" -o jsonpath='{.items[*].metadata.name}')"
fault_uid="$(kubectl -n "$namespace" get "pod/$fault_pod" -o jsonpath='{.metadata.uid}')"
test -n "$fault_uid" && test "$fault_uid" != "$candidate_uid"
snapshot_completion_counts before-fault
baseline_count="$(< "$release_dir/completions-before-fault-$stable_service.txt")"
new_candidate_count="$(< "$release_dir/completions-before-fault-$candidate.txt")"
test "$baseline_count" != "$new_candidate_count"
trap restore_route_on_exit EXIT
retarget_service "$stable_service" "$candidate"
wait_for_service_pod "$fault_uid" "$new_candidate_count"
observe_release fault-candidate-preflight
test "$(read_decision fault-candidate-preflight)" = allow
snapshot_route "$stable_service" fault-candidate "$candidate"

phase_file=/tmp/kind-interrupted-stream-phases.json
ready_file=/tmp/kind-interrupted-stream-ready
mark_phase stable
start_held_stream interruption candidate interrupt
trap 'kill "$stream_pid" 2>/dev/null || true; restore_route_on_exit' EXIT
wait_for_held_stream

mark_phase switch_requested
retarget_service "$candidate" "$stable_service"
wait_for_service_pod "$original_uid" "$baseline_count"
observe_release before-pod-loss
test "$(read_decision before-pod-loss)" = allow
mark_phase fresh_gate_passed
gateway_metrics "$candidate" > "$release_dir/before-pod-loss-metrics.json"
python3 -c 'import json,sys; assert json.load(sys.stdin)["active"] == 1' \
  < "$release_dir/before-pod-loss-metrics.json"
test "$(kubectl -n "$namespace" get "pod/$fault_pod" -o jsonpath='{.metadata.uid}')" = "$fault_uid"
test "$(kubectl -n "$namespace" get service "$stable_service" -o jsonpath='{.spec.selector.app}')" = "$stable_service"
mark_phase fault_requested
kubectl -n "$namespace" delete "pod/$fault_pod" --grace-period=1 --wait=false
wait "$stream_pid"
deadline=$((SECONDS + 45))
while (( SECONDS < deadline )); do
  lost_pod="$(kubectl -n "$namespace" --request-timeout=6s get "pod/$fault_pod" --ignore-not-found -o name)"
  if [[ -z "$lost_pod" ]]; then break; fi
  sleep 0.5
done
test -z "$lost_pod"
observe_release after-pod-loss
test "$(read_decision after-pod-loss)" = allow
snapshot_route "$stable_service" after-pod-loss
trap - EXIT

# Clean up the disposable candidate Deployment and its policy.

kubectl -n "$namespace" delete deployment "$candidate" --timeout=60s
kubectl delete -f "$RUNNER_TEMP/isolated-candidate-policy.json"

# Remove the live pod in place and observe recovery through the unchanged stable Service.
observe_release live-loss-baseline
test "$(read_decision live-loss-baseline)" = allow
snapshot_route "$stable_service" before-live-loss
live_pod="$(kubectl -n "$namespace" get pods -l "app=$stable_service" -o jsonpath='{.items[*].metadata.name}')"
test "$(kubectl -n "$namespace" get "pod/$live_pod" -o jsonpath='{.metadata.uid}')" = "$original_uid"

phase_file=/tmp/kind-live-loss-phases.json
ready_file=/tmp/kind-live-loss-ready
mark_phase stable
start_sampler live_loss "$release_dir/live-loss-observations.json"
mark_phase loss_requested
kubectl -n "$namespace" delete "pod/$live_pod" --grace-period=1 --wait=false

replacement_uid=
deadline=$((SECONDS + 90))
while (( SECONDS < deadline )); do
  ready_uid="$(kubectl -n "$namespace" --request-timeout=6s get endpointslice \
    -l "kubernetes.io/service-name=$stable_service" -o json | python3 -c '
import json
import sys

uids = [endpoint["targetRef"]["uid"]
        for item in json.load(sys.stdin)["items"]
        for endpoint in (item.get("endpoints") or [])
        if endpoint.get("conditions", {}).get("ready") is True and endpoint.get("targetRef", {}).get("uid")]
if len(uids) == 1:
    print(uids[0])
')"
  if [[ -n "$ready_uid" && "$ready_uid" != "$original_uid" ]]; then
    replacement_uid="$ready_uid"
    break
  fi
  sleep 0.25
done
test -n "$replacement_uid"
test -z "$(kubectl -n "$namespace" get "pod/$live_pod" --ignore-not-found -o name)"
probe live-loss-reference reachable approved-client allowed "$service_ip" 8000
snapshot_route "$stable_service" after-live-loss
test "$(stage_uid after-live-loss)" = "$replacement_uid"
observe_release live-loss-recovered
test "$(read_decision live-loss-recovered)" = allow
mark_phase recovery_verified
stop_sampler

# Repeat active pod loss with two ready replicas and fresh caller connections.
ready_replica_routes() {
  kubectl -n "$namespace" --request-timeout=6s get endpointslice \
    -l "kubernetes.io/service-name=$stable_service" -o json | python3 -c '
import json
import sys

routes = {}
for item in json.load(sys.stdin)["items"]:
    for endpoint in (item.get("endpoints") or []):
        pod = endpoint.get("targetRef") or {}
        if endpoint.get("conditions", {}).get("ready") is True and pod.get("kind") == "Pod" and pod.get("uid"):
            routes[pod["uid"]] = pod["name"]
print(json.dumps(routes, sort_keys=True))
'
}

kubectl -n "$namespace" scale deployment "$stable_service" --current-replicas=1 --replicas=2
kubectl -n "$namespace" rollout status "deployment/$stable_service" --timeout=90s
deadline=$((SECONDS + 30))
while (( SECONDS < deadline )); do
  ready_replica_routes > "$release_dir/replicas-before-loss.json"
  if python3 -c 'import json,sys; raise SystemExit(len(json.load(sys.stdin)) != 2)' \
    < "$release_dir/replicas-before-loss.json"; then
    break
  fi
  sleep 0.25
done
read -r victim_uid victim_name survivor_uid survivor_name < <(python3 - "$release_dir/replicas-before-loss.json" <<'PY'
import json
import sys
from pathlib import Path

victim, survivor = sorted(json.loads(Path(sys.argv[1]).read_text()).items())
print(*victim, *survivor)
PY
)
test "$(kubectl -n "$namespace" get "pod/$victim_name" -o jsonpath='{.metadata.uid}')" = "$victim_uid"
replica_completion_count() {
  gateway_metrics "$stable_service" "pod/$1" |
    python3 -c 'import json,sys; print(json.load(sys.stdin)["outcomes"].get("completed", 0))'
}
victim_start="$(replica_completion_count "$victim_name")"
survivor_start="$(replica_completion_count "$survivor_name")"
phase_file=/tmp/kind-replicated-loss-phases.json
ready_file=/tmp/kind-replicated-loss-ready
mark_phase stable
start_sampler replicated_loss "$release_dir/replicated-loss-observations.json"

baseline_deadline=$((SECONDS + 15))
both_sampled=false
while (( SECONDS < baseline_deadline )); do
  victim_sampled="$(replica_completion_count "$victim_name")"
  survivor_sampled="$(replica_completion_count "$survivor_name")"
  if (( victim_sampled > victim_start && survivor_sampled > survivor_start )); then
    both_sampled=true
    break
  fi
  sleep 0.25
done
test "$both_sampled" = true
printf '%s\t%s\n' "$((victim_sampled - victim_start))" "$((survivor_sampled - survivor_start))" \
  > "$release_dir/replica-baseline-probe-deltas.tsv"

mark_phase loss_requested
kubectl -n "$namespace" delete "pod/$victim_name" --grace-period=1 --wait=false
sole_survivor=false
replicas_restored=false
deadline=$((SECONDS + 90))
while (( SECONDS < deadline )); do
  routes="$(ready_replica_routes)"
  if [[ "$sole_survivor" == false ]] && python3 -c '
import json,sys
raise SystemExit(list(json.loads(sys.argv[1])) != [sys.argv[2]])
' "$routes" "$survivor_uid"; then
    printf '%s\n' "$routes" > "$release_dir/replicas-during-loss.json"
    mark_phase survivor_only
    sole_survivor=true
  fi
  if python3 -c '
import json,sys
routes = json.loads(sys.argv[1])
raise SystemExit(not (len(routes) == 2 and sys.argv[2] in routes and sys.argv[3] not in routes))
' "$routes" "$survivor_uid" "$victim_uid"; then
    printf '%s\n' "$routes" > "$release_dir/replicas-after-loss.json"
    replicas_restored=true
    break
  fi
  sleep 0.25
done
test "$sole_survivor" = true
test "$replicas_restored" = true
mark_phase replicas_restored
test -z "$(kubectl -n "$namespace" get "pod/$victim_name" --ignore-not-found -o name)"
observe_release replicated-loss-recovered
test "$(read_decision replicated-loss-recovered)" = allow
mark_phase recovery_verified
stop_sampler
kubectl -n "$namespace" get service "$stable_service" -o json > "$release_dir/replicated-service.json"

python3 - "$release_dir" "$stable_service" "$candidate" <<'PY' | tee "$release_dir/promotion-summary.json"
import json
import sys
from pathlib import Path

directory = Path(sys.argv[1])
stable, candidate = sys.argv[2:]
def read(prefix, stage):
    return json.loads((directory / f"{prefix}-{stage}.json").read_text())

origin = read("route", "promotion-origin")
staged = read("route", "promotion-candidate")
promoted = read("route", "promotion-live")
restored = read("route", "promotion-restored")
assert promoted["ready_pod_uid"] == staged["ready_pod_uid"] != origin["ready_pod_uid"]
assert promoted["selector"] == staged["selector"] == {"app": candidate}
assert promoted["service_uid"] == origin["service_uid"] != staged["service_uid"]
assert restored == origin
checks = {}
for stage in ("preflight", "live", "restored"):
    audit = read("release", f"promotion-{stage}")
    gate = audit["gate"]
    assert audit["unauthenticated_http_status"] == 401
    assert gate["decision"] == "allow"
    assert all(row["attempted"] == row["completed"] == row["matched"] == 12
               for row in gate["by_language"].values())
    checks[stage] = gate["by_language"]

increments = {}
for label, prior, next_stage, expected in (
    ("after_promotion", "before", "promoted", {stable: 0, candidate: 24}),
    ("after_restore", "promoted", "restored", {stable: 24, candidate: 0}),
):
    def completions(stage, app):
        return int((directory / f"completions-{stage}-{app}.txt").read_text())

    increments[label] = {app: completions(next_stage, app) - completions(prior, app)
                         for app in (stable, candidate)}
    assert increments[label] == expected, increments[label]

print(json.dumps({"route_restored": True, "service_uid_unchanged": True, "checks": checks,
                  "completed_request_deltas": increments}, indent=2))
PY

python3 - "$release_dir" "$stable_service" "$candidate" <<'PY' | tee "$release_dir/promotion-caller-summary.json"
import json
import sys
from collections import Counter
from pathlib import Path

directory = Path(sys.argv[1])
apps = sys.argv[2:]

def read(name):
    return json.loads((directory / f"{name}.json").read_text())

assert read("route-continuity-promoted") == read("route-promotion-live")
assert read("route-continuity-restored") == read("route-promotion-origin")
trace = read("promotion-caller-observations")
assert trace["scenario"] == "promotion" and trace["caller_loops"] == 2
samples = trace["samples"]
phases = trace["phase_elapsed_seconds"]
requests = [request for pair in samples for request in pair["requests"]]
outcomes = Counter(request["outcome"] for request in requests)
workers = Counter(pair["worker"] for pair in samples)
assert set(workers) == {1, 2}

def maximum_in_flight(start, end):
    events = []
    for request in requests:
        first = max(start, request["started_seconds"])
        last = min(end, request["completed_seconds"])
        if first < last:
            events.extend(((first, 1), (last, -1)))
    active = maximum = 0
    for _, change in sorted(events):
        active += change
        maximum = max(maximum, active)
    return maximum
wrong = sum(request["outcome"] == "completed" and not request["exact_match"]
            for pair in samples for request in pair["requests"])
def correct(pair):
    return all(request["outcome"] == "completed" and request["exact_match"] for request in pair["requests"])

correct_pairs = [pair for pair in samples if correct(pair)]
windows = {}
for window, start_label, end_label in (
    ("baseline", "stable", "promotion_requested"),
    ("promotion", "promotion_requested", "promotion_converged"),
    ("promoted", "promotion_converged", "switchback_requested"),
    ("switchback", "switchback_requested", "switchback_converged"),
    ("restored", "switchback_converged", "finished"),
):
    start, end = phases[start_label], phases[end_label]
    overlapping = [pair for pair in samples if pair["started_seconds"] < end and pair["completed_seconds"] > start]
    windows[window] = {
        "seconds_between_markers": round(end - start, 4),
        "overlapping_pairs": len(overlapping),
        "overlapping_correct_pairs": sum(correct(pair) for pair in overlapping),
        "max_caller_requests_in_flight": maximum_in_flight(start, end),
    }
for window in ("baseline", "promoted", "restored"):
    assert windows[window]["overlapping_correct_pairs"] > 0
peak = maximum_in_flight(0, samples[-1]["completed_seconds"])
assert peak == 2
assert len(samples) == trace["summary"]["sample_pairs"]
assert len(correct_pairs) == trace["summary"]["correct_pairs"]

def completions(stage, app):
    return int((directory / f"completions-{stage}-{app}.txt").read_text())

pod_completions = {app: completions("concurrent", app) - completions("restored", app) for app in apps}
assert all(count > 0 for count in pod_completions.values())
assert sum(pod_completions.values()) == outcomes["completed"]

print(json.dumps({
    "caller_loops": trace["caller_loops"],
    "pairs_per_worker": workers,
    "max_caller_requests_in_flight": peak,
    "pod_completed_requests": pod_completions,
    "request_count": sum(outcomes.values()),
    "request_outcomes": outcomes,
    "completed_wrong_answers": wrong,
    "correct_pairs": len(correct_pairs),
    "longest_observed_gap_between_correct_pairs_seconds": (round(max(
        following["completed_seconds"] - previous["completed_seconds"]
        for previous, following in zip(correct_pairs, correct_pairs[1:])
    ), 4) if len(correct_pairs) > 1 else None),
    "windows": windows,
}, indent=2))
PY

python3 - "$release_dir" "$stable_service" "$candidate" <<'PY' | tee "$release_dir/held-stream-summary.json"
import json
import sys
from pathlib import Path

directory = Path(sys.argv[1])
stable, candidate = sys.argv[2:]

def read(name):
    return json.loads((directory / f"{name}.json").read_text())

def completions(stage, app):
    return int((directory / f"completions-{stage}-{app}.txt").read_text())

summary = {}
for stage, prior, origin, source, destination, route in (
    ("promotion", "concurrent", "original", stable, candidate, "promotion-live"),
    ("switchback", "stream-promotion", "candidate", candidate, stable, "promotion-origin"),
):
    held = read(f"held-stream-{stage}")
    assert held["stream_origin"] == origin
    assert read(f"route-stream-{stage}") == read(f"route-{route}")
    assert held["events"][-1]["type"] == "completed"
    assert held["events"][-1]["elapsed_seconds"] > held["fresh_gate_passed_seconds"]
    gate = read(f"release-stream-{stage}")["gate"]
    assert gate["decision"] == "allow"
    assert all(row["attempted"] == row["completed"] == row["matched"] == 12
               for row in gate["by_language"].values())
    increments = {app: completions(f"stream-{stage}", app) - completions(prior, app)
                  for app in (stable, candidate)}
    assert increments == {source: 1, destination: 24}, increments
    summary[stage] = {**held, "fresh_exact_answers": 24, "completed_request_deltas": increments}
print(json.dumps(summary, indent=2))
PY

python3 - "$release_dir" <<'PY' | tee "$release_dir/pod-retirement-summary.json"
import json
import sys
from pathlib import Path

directory = Path(sys.argv[1])

def read(name):
    return json.loads((directory / f"{name}.json").read_text())

busy = read("retiring-gateway-open-stream")
idle = read("retiring-gateway-drained")
assert busy["active"] == 1 and idle["active"] == 0
assert idle["outcomes"]["completed"] - busy["outcomes"]["completed"] == 1
assert read("retiring-pods-after-scale")["items"] == []
assert read("route-after-retirement") == read("route-promotion-origin")
gate = read("release-after-retirement")["gate"]
assert gate["decision"] == "allow"
assert all(row["attempted"] == row["completed"] == row["matched"] == 12
           for row in gate["by_language"].values())
phases = read("retirement-markers")
ordered = ("switch_requested", "fresh_gate_passed", "retiring_active_observed", "stream_completed",
           "drain_zero", "scale_requested", "pod_gone", "post_retirement_gate_passed")
assert all(phases[a] < phases[b] for a, b in zip(ordered, ordered[1:]))
start = phases["switch_requested"]
print(json.dumps({
    "retired_pod_uid": read("route-promotion-candidate")["ready_pod_uid"],
    "retiring_active_requests": [busy["active"], idle["active"]],
    "retiring_stream_completions": 1,
    "remaining_retiring_pods": 0,
    "post_retirement_stable_exact_matches": 24,
    "elapsed_seconds_since_switch_requested": {name: round(phases[name] - start, 4) for name in ordered},
}, indent=2))
PY

python3 - "$release_dir" <<'PY' | tee "$release_dir/pod-loss-summary.json"
import json
import sys
from pathlib import Path

directory = Path(sys.argv[1])

def read(name):
    return json.loads((directory / f"{name}.json").read_text())

interrupted = read("held-stream-interruption")
assert interrupted["stream_origin"] == "candidate" and interrupted["interruption"]
assert read("before-pod-loss-metrics")["active"] == 1
candidate = read("route-fault-candidate")
original = read("route-promotion-origin")
assert candidate["ready_pod_uid"] != original["ready_pod_uid"]
assert candidate["ready_pod_uid"] != read("route-promotion-candidate")["ready_pod_uid"]
assert candidate["service_uid"] == original["service_uid"]
assert read("route-after-pod-loss") == original
for phase in ("fault-candidate-preflight", "before-pod-loss", "after-pod-loss"):
    gate = read(f"release-{phase}")["gate"]
    assert gate["decision"] == "allow"
    assert all(row["attempted"] == row["completed"] == row["matched"] == 12
               for row in gate["by_language"].values())
print(json.dumps({**interrupted, "interrupted_pod_uid": candidate["ready_pod_uid"],
                  "active_requests_before_delete": 1, "interrupted_pod_absent": True,
                  "fresh_correct_after_pod_loss": 24,
                  "fault_marker_to_interruption_seconds": round(
                      interrupted["stream_end_seconds"] - interrupted["fault_requested_seconds"], 4)}, indent=2))
PY

python3 - "$release_dir" <<'PY' | tee "$release_dir/live-pod-loss-summary.json"
import json
import sys
from collections import Counter
from pathlib import Path

directory = Path(sys.argv[1])

def read(name):
    return json.loads((directory / f"{name}.json").read_text())

before = read("route-before-live-loss")
after = read("route-after-live-loss")
assert all(before[key] == after[key] for key in ("service_uid", "selector", "deployment_revision"))
assert before["ready_pod_uid"] != after["ready_pod_uid"]
for stage in ("baseline", "recovered"):
    audit = read(f"release-live-loss-{stage}")
    assert audit["unauthenticated_http_status"] == 401
    assert audit["gate"]["decision"] == "allow"
    assert all(row["attempted"] == row["completed"] == row["matched"] == 12
               for row in audit["gate"]["by_language"].values())

trace = read("live-loss-observations")
assert trace["scenario"] == "live_loss" and trace["caller_loops"] == 1
phases = trace["phase_elapsed_seconds"]
request_mark = phases["loss_requested"]
def correct(pair):
    return all(request["outcome"] == "completed" and request["exact_match"]
               for request in pair["requests"])

pairs = trace["samples"]
post_fault = [pair for pair in pairs if pair["completed_seconds"] > request_mark]
first_incomplete = next(pair for pair in post_fault if any(
    request["outcome"] != "completed" for request in pair["requests"]
))
first_correct = next(pair for pair in post_fault
                     if pair["started_seconds"] >= first_incomplete["completed_seconds"] and correct(pair))
outcomes = Counter(request["outcome"] for pair in pairs for request in pair["requests"])
print(json.dumps({
    "request_count": sum(outcomes.values()),
    "request_outcomes": outcomes,
    "completed_wrong_answers": sum(request["outcome"] == "completed" and not request["exact_match"]
                                   for pair in pairs for request in pair["requests"]),
    "first_incomplete_pair_completed_seconds": first_incomplete["completed_seconds"],
    "first_recovered_pair_completed_seconds": first_correct["completed_seconds"],
    "observed_incomplete_pair_to_correct_pair_seconds": round(
        first_correct["completed_seconds"] - first_incomplete["completed_seconds"], 4),
    "loss_marker_to_correct_pair_seconds": round(first_correct["completed_seconds"] - request_mark, 4),
    "loss_marker_to_full_gate_seconds": round(phases["recovery_verified"] - request_mark, 4),
    "full_post_recovery_exact_matches": 24,
    "service_identity_unchanged": True,
    "replacement_uid_differs": True,
}, indent=2))
PY

python3 - "$release_dir" <<'PY' | tee "$release_dir/replicated-pod-loss-summary.json"
import json
import sys
from collections import Counter
from pathlib import Path

directory = Path(sys.argv[1])

def read(name):
    return json.loads((directory / f"{name}.json").read_text())

before = set(read("replicas-before-loss"))
during = set(read("replicas-during-loss"))
after = set(read("replicas-after-loss"))
baseline_deltas = [int(value) for value in (directory / "replica-baseline-probe-deltas.tsv").read_text().split()]
assert len(before) == len(after) == 2 and len(during) == 1 and before & after == during
assert len(baseline_deltas) == 2 and all(delta > 0 for delta in baseline_deltas)
service = read("replicated-service")
single_route = read("route-after-live-loss")
assert service["metadata"]["uid"] == single_route["service_uid"]
assert service["spec"]["selector"] == single_route["selector"]

trace = read("replicated-loss-observations")
assert trace["scenario"] == "replicated_loss" and trace["caller_loops"] == 1
phases = trace["phase_elapsed_seconds"]
assert phases["loss_requested"] < phases["survivor_only"] < phases["replicas_restored"] < phases["recovery_verified"]
requests = [row for pair in trace["samples"] for row in pair["requests"]]
def summarize(items):
    return {
        "requests": len(items),
        "outcomes": dict(Counter(r["outcome"] for r in items)),
        "wrong_completed_responses": sum(r["outcome"] == "completed" and not r["exact_match"] for r in items),
    }
one_replica_window = [r for r in requests
                      if r["started_seconds"] >= phases["survivor_only"]
                      and r["completed_seconds"] <= phases["replicas_restored"]]
assert any(r["outcome"] == "completed" and r["exact_match"] for r in one_replica_window)
gate = read("release-replicated-loss-recovered")["gate"]
assert gate["decision"] == "allow"
assert all(row["attempted"] == row["completed"] == row["matched"] == 12
           for row in gate["by_language"].values())
print(json.dumps({
    "victim_uid": next(iter(before - during)), "survivor_uid": next(iter(during)),
    "replacement_uid": next(iter(after - during)),
    "pre_loss_gateway_completion_deltas": dict(zip(("victim", "survivor"), baseline_deltas)),
    "all_probes": summarize(requests),
    "fully_within_observed_single_ready_endpoint_window": summarize(one_replica_window),
    "loss_marker_to_two_ready_seconds": round(phases["replicas_restored"] - phases["loss_requested"], 4),
    "loss_marker_to_full_gate_seconds": round(phases["recovery_verified"] - phases["loss_requested"], 4),
    "post_recovery_gate_exact_matches": 24,
    "comparison_single_replica": read("live-pod-loss-summary"),
}, indent=2))
PY
