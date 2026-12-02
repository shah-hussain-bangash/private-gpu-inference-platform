# Sourced only after the caller, endpoint placement and disposable worker ownership are verified.
lease_renewal() {
  kubectl -n kube-node-lease --request-timeout=5s get lease "$victim_node" -o jsonpath='{.spec.renewTime}'
}

node_ready_status() {
  kubectl --request-timeout=5s get node "$victim_node" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}'
}

victim_pod_uid="$(python3 -c 'import json,sys; (uid,) = json.load(sys.stdin)[sys.argv[1]]; print(uid)' \
  "$victim_node" < "$release_dir/worker-endpoints-before.json")"
victim_pod_ip="$(kubectl -n "$namespace" get pods -l app=private-inference \
  --field-selector "spec.nodeName=$victim_node" -o json | python3 -c '
import json,sys
pod, = (p for p in json.load(sys.stdin)["items"] if p["metadata"]["uid"] == sys.argv[1])
print(pod["status"]["podIP"])
' "$victim_pod_uid")"
test -n "$victim_pod_ip"
test "$(node_ready_status)" = True

kubelet_pid="$(docker exec "$victim_node" systemctl show kubelet --property=MainPID --value)"
[[ "$kubelet_pid" =~ ^[1-9][0-9]+$ ]]
kubelet_signal() {
  docker exec "$victim_node" sh -eu -c '
    test "$(cat "/proc/$1/comm")" = kubelet
    kill "-$2" "$1"
  ' sh "$kubelet_pid" "$1"
}
assert_kubelet_paused() {
  docker exec "$victim_node" sh -eu -c '
    test "$(cat "/proc/$1/comm")" = kubelet
    awk "\$1 == \"State:\" && \$2 == \"T\" {paused=1} END {exit !paused}" "/proc/$1/status"
  ' sh "$kubelet_pid"
}

# Synchronize to an observed lease renewal so heartbeat age is similar across profiles.
old_lease="$(lease_renewal)"
fresh_lease=""
deadline=$((SECONDS + 24))
while (( SECONDS < deadline )); do
  fresh_lease="$(lease_renewal)"
  if [[ -n "$fresh_lease" && "$fresh_lease" != "$old_lease" ]]; then break; fi
  sleep 0.25
done
test -n "$fresh_lease"
test "$fresh_lease" != "$old_lease"
trap 'kubelet_signal CONT >/dev/null 2>&1 || true' EXIT
kubelet_signal STOP
paused_at=$SECONDS
assert_kubelet_paused
paused_lease="$(lease_renewal)"
test -n "$paused_lease"

trace_path="$release_dir/heartbeat-pause-observations.jsonl"
: > "$trace_path"
record_heartbeat_sample() {
  local stage=$1 ready endpoints lease
  ready="$(node_ready_status)"
  endpoints="$(worker_endpoints)"
  lease="$(lease_renewal)"
  python3 -c '
import json,sys
stage, ready, endpoints, lease, elapsed = sys.argv[1:]
print(json.dumps({"stage":stage, "node_ready":ready, "ready_endpoints":json.loads(endpoints),
                  "lease_renew_time":lease, "elapsed_seconds":int(elapsed)}))
' "$stage" "$ready" "$endpoints" "$lease" "$((SECONDS - paused_at))" >> "$trace_path"
}
while (( SECONDS - paused_at < 33 )); do
  record_heartbeat_sample pause
  sleep 0.75
done
assert_kubelet_paused
record_heartbeat_sample direct_gate_started
observe_release heartbeat-paused-pod "$victim_pod_ip"
test "$(read_decision heartbeat-paused-pod)" = allow
assert_kubelet_paused
record_heartbeat_sample direct_gate_passed
while (( SECONDS - paused_at < 36 )); do
  record_heartbeat_sample pause
  sleep 0.25
done
test "$(lease_renewal)" = "$paused_lease"
kubelet_signal CONT
resumed_at=$SECONDS
trap - EXIT

deadline=$((SECONDS + 60))
resumed_lease=""
while (( SECONDS < deadline )); do
  resumed_lease="$(lease_renewal)"
  if [[ "$(node_ready_status)" == True && -n "$resumed_lease" && "$resumed_lease" != "$paused_lease" ]]; then break; fi
  sleep 0.5
done
test "$(node_ready_status)" = True
test -n "$resumed_lease"
test "$resumed_lease" != "$paused_lease"
wait_worker_endpoints 2 heartbeat-endpoints-recovered
observe_release heartbeat-restored-service
test "$(read_decision heartbeat-restored-service)" = allow

python3 - "$release_dir" "$victim_node" "$victim_pod_uid" "$paused_lease" "$resumed_lease" \
  "$((resumed_at - paused_at))" <<'PY' | tee "$release_dir/heartbeat-pause-summary.json"
import json
import sys
from pathlib import Path

directory = Path(sys.argv[1])
victim, victim_uid, paused_lease, resumed_lease = sys.argv[2:6]
pause_seconds = int(sys.argv[6])

def read(name):
    return json.loads((directory / f"{name}.json").read_text())

before = read("worker-endpoints-before")
after = read("heartbeat-endpoints-recovered")
assert before == after and before[victim] == [victim_uid]
rows = [json.loads(line) for line in (directory / "heartbeat-pause-observations.jsonl").read_text().splitlines()]
start, end = (next(row for row in rows if row["stage"] == stage)
              for stage in ("direct_gate_started", "direct_gate_passed"))
assert len(rows) > 5 and all(row["lease_renew_time"] == paused_lease for row in rows)
assert 36 <= pause_seconds <= 46 and resumed_lease != paused_lease
for stage in ("stable", "heartbeat-paused-pod", "heartbeat-restored-service"):
    report = read(f"release-{stage}")
    assert report["unauthenticated_http_status"] == 401 and report["gate"]["decision"] == "allow"
    assert all(row["attempted"] == row["completed"] == row["matched"] == 12
               for row in report["gate"]["by_language"].values())
unready = next((row for row in rows if row["node_ready"] != "True"), None)
withdrawn = next((row for row in rows if victim not in row["ready_endpoints"]), None)
print(json.dumps({
    "paused_worker": victim,
    "kubelet_pause_seconds": pause_seconds,
    "observed_lease_unchanged_while_paused": True,
    "first_observed_unready_seconds": unready["elapsed_seconds"] if unready else None,
    "first_observed_endpoint_withdrawal_seconds": withdrawn["elapsed_seconds"] if withdrawn else None,
    "node_ready_around_direct_gate": [start["node_ready"], end["node_ready"]],
    "victim_endpoint_ready_around_direct_gate": [victim in row["ready_endpoints"] for row in (start, end)],
    "direct_pod_gate_exact_matches": 24,
    "post_resume_service_gate_exact_matches": 24,
    "same_pod_endpoints_after_resume": True,
}, indent=2))
PY
