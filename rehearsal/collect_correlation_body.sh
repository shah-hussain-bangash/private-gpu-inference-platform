#!/usr/bin/env bash
# Read-only, filtered capture from the owned disposable kind rehearsal.
set -euo pipefail
destination=$1
bounded_kubectl() {
  local status
  if timeout --foreground --kill-after=1s 6s kubectl --request-timeout=5s "$@" 2>/dev/null; then
    return 0
  else
    status=$?
    if [[ "$status" == 124 || "$status" == 137 ]]; then
      echo "Correlation Kubernetes read timed out; capture incomplete." >&2
      if [[ -d "$destination" ]]; then
        printf '%s\n' 'Kubernetes read timed out; partial capture.' >> "$destination/capture-errors.txt"
      fi
    fi
    return "$status"
  fi
}
if [[ "$(bounded_kubectl config current-context)" != kind-inference-cpu-admission ]] ||
   [[ "$(bounded_kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')" != https://127.0.0.1:* ]]; then
  echo 'Correlation capture requires the disposable CPU admission cluster.' >&2
  exit 2
fi
mkdir -p "$destination"
if ! (set -o noclobber; printf '%s\n' 'Capture pending; completion not established.' > "$destination/capture-pending.txt"); then
  echo 'Correlation capture is already pending; use a fresh run destination.' >&2
  exit 2
fi
bash rehearsal/collect_network_counters.sh > "$destination/network-counters.jsonl" || true
# These are generated synthetic phase/probe records, never credentials or payloads.
for file in kind-isolated-phases.json kind-isolated-phases.progress.jsonl \
            kind-promotion-phases.json kind-promotion-phases.progress.jsonl \
            kind-held-promotion-phases.json kind-held-switchback-phases.json \
            kind-interrupted-stream-phases.json; do
  bounded_kubectl -n approved-client exec allowed -- cat "/tmp/$file" \
    | python -c 'import sys; sys.stdout.buffer.write(sys.stdin.buffer.read(8388608))' \
      > "$destination/$file" || true
done
bounded_kubectl -n gpu-rehearsal get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.spec.nodeName}{"\n"}{end}' \
  > "$destination/pods.tsv" || true
count=0
while read -r pod; do
  count=$((count + 1))
  if (( count > 16 )); then
    echo "Correlation pod inventory exceeded 16; capture incomplete." >&2
    exit 2
  fi
  name="${pod#pod/}"
  [[ "$name" =~ ^[a-z0-9][a-z0-9-]{0,100}$ ]] || continue
  for container in gateway vllm; do
    bounded_kubectl -n gpu-rehearsal logs "$pod" -c "$container" --tail=20000 --limit-bytes=8388608 \
      | python -m rehearsal.trace_gateway > "$destination/trace-$name-$container.json" || true
  done
done < <(bounded_kubectl -n gpu-rehearsal get pods -o name || true)

if [[ -f "$destination/capture-errors.txt" ]]; then exit 1; fi
rm -- "$destination/capture-pending.txt"
