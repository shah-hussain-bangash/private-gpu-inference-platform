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
kubectl -n "$namespace" create configmap protocol-fixture --from-file=rehearsal/protocol_fixture.py
kubectl -n "$namespace" create secret generic admission-fixture-secret \
  --from-literal=gateway-token="$(openssl rand -hex 24)" \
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
    args=[], env=[],
    resources={"requests": {"cpu": "50m", "memory": "128Mi"}, "limits": {"memory": "512Mi"}},
    volumeMounts=[{"name": "fixture", "mountPath": "/app/protocol_fixture.py",
                   "subPath": "protocol_fixture.py", "readOnly": True}],
)
pod["volumes"] = [{"name": "fixture", "configMap": {"name": "protocol-fixture"}}]
Path(workload_path).write_text(json.dumps({"apiVersion": "v1", "kind": "List", "items": [deployment, service]}))
Path(policy_path).write_text(json.dumps(policy))
PY
kubectl apply -f "$RUNNER_TEMP/cpu-fixture-workload.json"
kubectl -n "$namespace" rollout status deployment/private-inference --timeout=90s

client() {
  local ns=$1 name=$2 label=$3
  kubectl -n "$ns" run "$name" --image="$image" --image-pull-policy=Never --restart=Never \
    --labels="private-inference-client=$label" --command -- python -c 'import time; time.sleep(180)'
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
