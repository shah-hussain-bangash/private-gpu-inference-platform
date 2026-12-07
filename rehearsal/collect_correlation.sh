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
