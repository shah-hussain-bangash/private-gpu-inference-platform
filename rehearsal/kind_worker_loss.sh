# Sourced by the context-checked disposable kind rehearsal once routing is verified.
worker_endpoints() {
  kubectl -n "$namespace" --request-timeout=6s get endpointslice \
    -l kubernetes.io/service-name=private-inference -o json | python3 -c '
import json
import sys

by_node = {}
for item in json.load(sys.stdin)["items"]:
    for endpoint in item.get("endpoints") or []:
        pod = endpoint.get("targetRef") or {}
        if endpoint.get("conditions", {}).get("ready") is True and endpoint.get("nodeName") and pod.get("uid"):
            by_node.setdefault(endpoint["nodeName"], []).append(pod["uid"])
print(json.dumps({node: sorted(set(uids)) for node, uids in by_node.items()}, sort_keys=True))
'
}

wait_worker_endpoints() {
  local deadline=$((SECONDS + 70)) expected=$1 report=$2
  while (( SECONDS < deadline )); do
    worker_endpoints > "$release_dir/$report.json"
    if python3 -c '
import json
import sys

mapping = json.load(sys.stdin)
raise SystemExit(len(mapping) != int(sys.argv[1]) or any(len(pods) != 1 for pods in mapping.values()))
' "$expected" < "$release_dir/$report.json"; then
      return
    fi
    sleep 0.5
  done
  echo "Timed out waiting for $expected ready worker endpoint(s)." >&2
  return 1
}

wait_worker_endpoints 2 worker-endpoints-before
read -r victim_node survivor_node < <(python3 -c 'import json,sys; print(*sorted(json.load(sys.stdin)))' \
  < "$release_dir/worker-endpoints-before.json")
for node in "$victim_node" "$survivor_node"; do
  [[ "$node" == "$cluster-worker" || "$node" == "$cluster-worker2" ]]
  test "$(docker inspect -f '{{ index .Config.Labels "io.x-k8s.kind.cluster" }}' "$node")" = "$cluster"
  test "$(docker inspect -f '{{ index .Config.Labels "io.x-k8s.kind.role" }}' "$node")" = worker
done
test "$(kubectl -n approved-client get pod allowed -o jsonpath='{.spec.nodeName}')" = "$cluster-control-plane"

case "${WORKER_EXERCISE:-worker-loss}" in
  heartbeat-pause) source rehearsal/kind_heartbeat_pause.sh; return ;;
  worker-loss) ;;
  *) echo "Unknown worker exercise." >&2; exit 2 ;;
esac

phase_file=/tmp/kind-worker-loss-phases.json
ready_file=/tmp/kind-worker-loss-ready
mark_phase stable
start_sampler worker_loss "$release_dir/worker-loss-observations.json"
trap 'kill "$sampler_pid" 2>/dev/null || true; docker start "$victim_node" >/dev/null 2>&1 || true' EXIT
mark_phase loss_requested
docker stop --timeout 1 "$victim_node"
test "$(docker inspect -f '{{.State.Running}}' "$victim_node")" = false

deadline=$((SECONDS + 85))
while (( SECONDS < deadline )); do
  node_ready="$(kubectl --request-timeout=6s get node "$victim_node" \
    -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}')"
  if [[ "$node_ready" == Unknown || "$node_ready" == False ]]; then break; fi
  sleep 0.5
done
[[ "$node_ready" == Unknown || "$node_ready" == False ]]
printf '%s\n' "$node_ready" > "$release_dir/victim-node-ready-status.txt"
mark_phase node_unready
wait_worker_endpoints 1 worker-endpoints-during
python3 -c 'import json,sys; assert list(json.load(sys.stdin)) == [sys.argv[1]]' "$survivor_node" \
  < "$release_dir/worker-endpoints-during.json"
mark_phase survivor_only
observe_release worker-survivor
test "$(read_decision worker-survivor)" = allow
test "$(docker inspect -f '{{.State.Running}}' "$victim_node")" = false

mark_phase restart_requested
docker start "$victim_node"
kubectl wait --for=condition=Ready "node/$victim_node" --timeout=75s
wait_worker_endpoints 2 worker-endpoints-after
mark_phase replicas_restored
restored_pod_ip="$(kubectl -n "$namespace" get pods -l app=private-inference \
  --field-selector "spec.nodeName=$victim_node" -o jsonpath='{.items[*].status.podIP}')"
test -n "$restored_pod_ip"

# Retain failed checks while the node returns to service. Each gate still needs an exact pass.
verify_restored_gate() {
  local stage=$1 host=$2 attempt
  for attempt in {1..4}; do
    if observe_release "$stage-$attempt" "$host" &&
        [[ "$(read_decision "$stage-$attempt")" == allow ]]; then
      cp "$release_dir/release-$stage-$attempt.json" "$release_dir/release-$stage.json"
      printf '%s\n' "$attempt" > "$release_dir/$stage-attempts.txt"
      return
    fi
    sleep 1
  done
  echo "The $stage gate did not pass after restart." >&2
  return 1
}

verify_restored_gate worker-restored-pod "$restored_pod_ip"
verify_restored_gate worker-restored "$service_ip"
mark_phase quality_verified
stop_sampler

python3 - "$release_dir" "$victim_node" "$survivor_node" <<'PY' | tee "$release_dir/worker-loss-summary.json"
import json
import sys
from collections import Counter
from pathlib import Path

directory, victim, survivor = Path(sys.argv[1]), sys.argv[2], sys.argv[3]

def read(name):
    return json.loads((directory / f"{name}.json").read_text())

before, during, after = (read(f"worker-endpoints-{stage}") for stage in ("before", "during", "after"))
assert set(before) == set(after) == {victim, survivor}
assert during == {survivor: before[survivor]} and after[survivor] == before[survivor]
for stage in ("stable", "worker-survivor", "worker-restored-pod", "worker-restored"):
    report = read(f"release-{stage}")
    assert report["unauthenticated_http_status"] == 401 and report["gate"]["decision"] == "allow"
    assert all(row["attempted"] == row["completed"] == row["matched"] == 12
               for row in report["gate"]["by_language"].values())

trace = read("worker-loss-observations")
assert trace["scenario"] == "worker_loss" and trace["caller_loops"] == 1
phases = trace["phase_elapsed_seconds"]
all_requests = [r for pair in trace["samples"] for r in pair["requests"]]

def summarize(start, end):
    requests = [r for r in all_requests if r["started_seconds"] >= start and r["completed_seconds"] <= end]
    return {"requests": len(requests), "outcomes": dict(Counter(r["outcome"] for r in requests)),
            "exact_completed": sum(r["outcome"] == "completed" and r["exact_match"] for r in requests)}

detection = [r for r in all_requests if r["started_seconds"] >= phases["loss_requested"]
             and r["completed_seconds"] <= phases["survivor_only"]]
def exact(attempt):
    return attempt["outcome"] == "completed" and attempt["exact_match"]

for request in all_requests:
    attempts = request["attempts"]
    assert 1 <= len(attempts) <= 2
    if len(attempts) == 2:
        assert not attempts[0]["delta_seen"] and attempts[0]["outcome"] != "completed"
    assert request["outcome"] == attempts[-1]["outcome"] and request["exact_match"] == attempts[-1]["exact_match"]
assert detection
comparison = {
    "logical_probes": len(detection),
    "first_attempt_exact": sum(exact(r["attempts"][0]) for r in detection),
    "final_exact": sum(exact(r["attempts"][-1]) for r in detection),
    "extra_retry_attempts": sum(len(r["attempts"]) - 1 for r in detection),
    "exact_answers_recovered_by_retry": sum(len(r["attempts"]) == 2 and exact(r["attempts"][-1])
                                           for r in detection),
    "first_attempt_outcomes": dict(Counter(r["attempts"][0]["outcome"] for r in detection)),
    "max_logical_request_seconds": round(max(r["completed_seconds"] - r["started_seconds"] for r in detection), 4),
}

survivor_probes = summarize(phases["survivor_only"], phases["restart_requested"])
assert survivor_probes["exact_completed"] >= 1
start = phases["loss_requested"]
print(json.dumps({
    "victim_worker": victim, "survivor_worker": survivor,
    "victim_ready_status_after_stop": (directory / "victim-node-ready-status.txt").read_text().strip(),
    "fault_marker_to_node_unready_seconds": round(phases["node_unready"] - start, 4),
    "fault_marker_to_survivor_only_seconds": round(phases["survivor_only"] - start, 4),
    "restart_marker_to_two_ready_seconds": round(phases["replicas_restored"] - phases["restart_requested"], 4),
    "probes_during_detection": summarize(start, phases["survivor_only"]),
    "detection_window_retry_comparison": comparison,
    "probes_while_only_survivor_ready_and_worker_stopped": survivor_probes,
    "probes_across_entire_observation": summarize(0, float("inf")),
    "restart_marker_to_quality_verified_seconds": round(phases["quality_verified"] - phases["restart_requested"], 4),
    "restored_pod_gate_attempts": int((directory / "worker-restored-pod-attempts.txt").read_text()),
    "restored_service_gate_attempts": int((directory / "worker-restored-attempts.txt").read_text()),
    "exact_gate_while_worker_stopped": 24, "exact_gate_restarted_pod": 24, "exact_gate_after_restart": 24,
}, indent=2))
PY
