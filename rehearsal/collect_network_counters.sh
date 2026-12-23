#!/usr/bin/env bash
# Read only fixed proc counters in the explicitly disposable admission cluster.
set -euo pipefail
if [[ "$(kubectl --request-timeout=5s config current-context)" != kind-inference-cpu-admission ]] ||
   [[ "$(kubectl --request-timeout=5s config view --minify -o jsonpath='{.clusters[0].cluster.server}')" != https://127.0.0.1:* ]]; then
  echo 'Counter capture requires the disposable CPU admission cluster.' >&2
  exit 2
fi
# No addresses, sockets, payloads, environment, process IDs or credential files.
read_counters='cat /proc/sys/kernel/random/boot_id; readlink /proc/self/ns/net; cat /proc/net/netstat'
{ timeout --foreground --kill-after=1s 5s kubectl -n approved-client exec allowed -- sh -c "$read_counters" 2>/dev/null || true; } |
  python -m rehearsal.network_counters capture --source caller || true
if ! pods="$(timeout --foreground --kill-after=1s 5s kubectl -n gpu-rehearsal get pods -o name 2>/dev/null)" || [[ -z "$pods" ]]; then
  python -m rehearsal.network_counters capture --source gateway-inventory </dev/null || true
else
count=0
while read -r pod; do
  count=$((count + 1))
  if [[ "$count" -gt 16 ]]; then
    python -m rehearsal.network_counters capture --source gateway-inventory </dev/null || true
    break
  fi
  name="${pod#pod/}"
  [[ "$name" =~ ^[a-z0-9][a-z0-9-]{0,100}$ ]] || continue
  { timeout --foreground --kill-after=1s 5s kubectl -n gpu-rehearsal exec "$pod" -c gateway -- sh -c "$read_counters" 2>/dev/null || true; } |
    python -m rehearsal.network_counters capture --source "gateway-$name" || true
done <<< "$pods"
fi
node=inference-cpu-admission-control-plane
if [[ "$(timeout --foreground --kill-after=1s 5s docker inspect --format '{{index .Config.Labels "io.x-k8s.kind.cluster"}}' "$node" 2>/dev/null || true)" == inference-cpu-admission ]]; then
  { timeout --foreground --kill-after=1s 5s docker exec "$node" sh -c "$read_counters" 2>/dev/null || true; } |
    python -m rehearsal.network_counters capture --source node || true
else
  python -m rehearsal.network_counters capture --source node </dev/null || true
fi
