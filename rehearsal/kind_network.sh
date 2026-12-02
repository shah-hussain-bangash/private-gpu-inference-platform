#!/usr/bin/env bash
set -euo pipefail

manifest=$1
evidence=$2
image=$3
cluster=inference-cpu-admission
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
python3 - "$manifest" "$image" "$RUNNER_TEMP/cpu-fixture-workload.json" "$RUNNER_TEMP/fixture-policy.json" <<'PY'
import json
import sys
from pathlib import Path

source, image, workload_path, policy_path = sys.argv[1:]
deployment, service, policy = json.loads(Path(source).read_text())["items"]
pod = deployment["spec"]["template"]["spec"]
gateway, serving = pod["containers"]
gateway.update(image=image, imagePullPolicy="Never")
serving.update(
    image=image, imagePullPolicy="Never",
    command=["python", "-m", "uvicorn", "protocol_fixture:app", "--host", "127.0.0.1", "--port", "8001"],
    args=[], env=[{"name": "FIXTURE_DATASET", "value": "/app/bilingual-holdout-v1.json"}],
    resources={"requests": {"cpu": "50m", "memory": "128Mi"}, "limits": {"memory": "512Mi"}},
    volumeMounts=[{"name": "fixture", "mountPath": "/app/protocol_fixture.py",
                   "subPath": "protocol_fixture.py", "readOnly": True},
                  {"name": "fixture", "mountPath": "/app/bilingual-holdout-v1.json",
                   "subPath": "bilingual-holdout-v1.json", "readOnly": True}],
)
pod["volumes"] = [{"name": "fixture", "configMap": {"name": "protocol-fixture"}}]
Path(workload_path).write_text(json.dumps({"apiVersion": "v1", "kind": "List", "items": [deployment, service]}))
Path(policy_path).write_text(json.dumps(policy))
PY
kubectl apply -f "$RUNNER_TEMP/cpu-fixture-workload.json"
kubectl -n "$namespace" rollout status deployment/private-inference --timeout=90s

client() {
  local ns=$1 name=$2 label=$3
  local -a env_flags=()
  if [[ "$name" == allowed ]]; then
    env_flags+=("--env=LOCAL_GATEWAY_TOKEN=$gateway_token" --override-type=strategic
      --overrides='{"apiVersion":"v1","spec":{"containers":[{"name":"allowed","volumeMounts":[{"name":"release-evaluation","mountPath":"/app/kind-data","readOnly":true}]}],"volumes":[{"name":"release-evaluation","configMap":{"name":"release-evaluation","items":[{"key":"evaluate.py","path":"rehearsal/evaluate.py"},{"key":"release_gate.py","path":"rehearsal/release_gate.py"},{"key":"rollout_probe.py","path":"rehearsal/rollout_probe.py"},{"key":"bilingual-holdout-v1.json","path":"evaluation/bilingual-holdout-v1.json"}]}}]}}')
  fi
  kubectl -n "$ns" run "$name" --image="$image" --image-pull-policy=Never --restart=Never \
    --labels="private-inference-client=$label" "${env_flags[@]}" --command -- python -c 'import time; time.sleep(480)'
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
  local stage=$1
  kubectl -n approved-client exec -i allowed -- python - "$service_ip" "$stage" "$GITHUB_SHA" <<'PY' > "$release_dir/release-$stage.json"
import asyncio
import json
import os
import sys

import httpx

sys.path.insert(0, "/app/kind-data")
from rehearsal.evaluate import DATASETS, evaluate
from rehearsal.release_gate import assess

host, stage, revision = sys.argv[1:]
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
        report = await evaluate(
            client, label=stage, revision=revision, environment=environment,
            dataset_path=dataset, max_output_tokens=budget,
        )
    gate = assess(
        report, dataset_path=dataset, revision=revision, environment=environment,
        max_output_tokens=budget, minima={"en": "1", "ar": "1"},
    )
    return {"stage": stage, "unauthenticated_http_status": denied.status_code,
            "report": report, "gate": gate}


print(json.dumps(asyncio.run(observe()), indent=2))
PY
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

mark_phase stable
kubectl -n approved-client exec allowed -- env PYTHONPATH=/app/kind-data \
  python -m rehearsal.rollout_probe "$service_ip" "$phase_file" "$ready_file" \
  > "$release_dir/rollout-client-observations.json" &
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
mark_phase finished
wait "$sampler_pid"
trap - EXIT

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
