#!/usr/bin/env bash
# Read-only, filtered capture from the owned disposable kind rehearsal.
set -euo pipefail
destination=$1
if [[ "$(kubectl config current-context)" != kind-inference-cpu-admission ]] ||
   [[ "$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')" != https://127.0.0.1:* ]]; then
  echo 'Correlation capture requires the disposable CPU admission cluster.' >&2
  exit 2
fi
mkdir -p "$destination"
bash rehearsal/collect_network_counters.sh > "$destination/network-counters.jsonl" || true
# These are generated synthetic phase/probe records, never credentials or payloads.
for file in kind-isolated-phases.json kind-isolated-phases.progress.jsonl \
            kind-promotion-phases.json kind-promotion-phases.progress.jsonl \
            kind-held-promotion-phases.json kind-held-switchback-phases.json \
            kind-interrupted-stream-phases.json; do
  kubectl -n approved-client exec allowed -- cat "/tmp/$file" 2>/dev/null \
    | python -c 'import sys; sys.stdout.buffer.write(sys.stdin.buffer.read(8388608))' \
      > "$destination/$file" || true
done
kubectl -n gpu-rehearsal get pods -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.metadata.uid}{"\t"}{.spec.nodeName}{"\n"}{end}' \
  > "$destination/pods.tsv" 2>/dev/null || true
while read -r pod; do
  name="${pod#pod/}"
  [[ "$name" =~ ^[a-z0-9-]+$ ]] || continue
  for container in gateway vllm; do
    kubectl -n gpu-rehearsal logs "$pod" -c "$container" --tail=20000 --limit-bytes=8388608 2>/dev/null \
      | python -m rehearsal.trace_gateway > "$destination/trace-$name-$container.json" || true
  done
done < <(kubectl -n gpu-rehearsal get pods -o name 2>/dev/null || true)
