"""Render signed, shared-state gateway, scheduled checks and private GPU workers."""

import argparse
import json
from pathlib import Path
import re

from pydantic import TypeAdapter

from deploy.managed_stage import render_bundle
from deploy.render import DNS_LABEL, IMAGE_DIGEST
from platform_local.catalog_signature import verify_catalog
from platform_local.managed_gateway import PlatformConfig
from platform_local.production_evidence import Deployment as DeploymentName
from platform_local.vllm_backend import validated_origin


def object_for(kind, name, namespace, api_version="v1", **fields):
    return {"apiVersion": api_version, "kind": kind, "metadata": {"name": name, "namespace": namespace}, **fields}


def cron(namespace, name, image, args, secret, schedule, volume=None, *, mount_path="/billing", read_only=True):
    container = {
        "name": "check", "image": image, "command": ["python", "-m"], "args": args,
        "envFrom": [{"secretRef": {"name": secret}}],
        "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
                            "capabilities": {"drop": ["ALL"]}},
        "resources": {"requests": {"cpu": "50m", "memory": "64Mi"}, "limits": {"cpu": "500m", "memory": "256Mi"}},
    }
    pod = {"restartPolicy": "Never", "automountServiceAccountToken": False,
           "securityContext": {"runAsNonRoot": True, "runAsUser": 10001, "seccompProfile": {"type": "RuntimeDefault"}},
           "containers": [container]}
    if volume:
        container["volumeMounts"] = [{"name": "data", "mountPath": mount_path, "readOnly": read_only}]
        pod["volumes"] = [{"name": "data", "persistentVolumeClaim": {"claimName": volume, "readOnly": read_only}}]
    return object_for("CronJob", name, namespace, "batch/v1", spec={
        "schedule": schedule, "concurrencyPolicy": "Forbid", "startingDeadlineSeconds": 300,
        "successfulJobsHistoryLimit": 3, "failedJobsHistoryLimit": 3,
        "jobTemplate": {"spec": {"backoffLimit": 0, "activeDeadlineSeconds": 600, "template": {
            "metadata": {"labels": {"private-inference-client": "approved", "app": name}}, "spec": pod}}},
    })


def gpu_autoscaler(namespace, name, settings):
    minimum, maximum = settings.get("min_replicas"), settings.get("max_replicas")
    target = settings.get("target_waiting_requests")
    metric = settings.get("metric", "gpuops_vllm_waiting_requests")
    if (any(type(value) is not int for value in (minimum, maximum, target))
            or not 1 <= minimum <= maximum <= 16 or not 1 <= target <= 1000
            or not isinstance(metric, str) or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,62}", metric)):
        raise ValueError("Configure bounded GPU replicas and a per-pod waiting-request metric.")
    return object_for("HorizontalPodAutoscaler", name, namespace, "autoscaling/v2", spec={
        "scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": name},
        "minReplicas": minimum, "maxReplicas": maximum,
        "metrics": [{"type": "Pods", "pods": {"metric": {"name": metric},
                     "target": {"type": "AverageValue", "averageValue": str(target)}}}],
        "behavior": {"scaleDown": {"stabilizationWindowSeconds": 300},
                     "scaleUp": {"policies": [{"type": "Pods", "value": 1, "periodSeconds": 60}]}},
    })


def gpu_objects(namespace, gateway_image, revision, target):
    name = "model-" + revision.name
    if len(name) > 63:
        raise ValueError("Keep model deployment names within Kubernetes DNS label limits.")
    image = target["image"]
    if not IMAGE_DIGEST.fullmatch(image) or image.split("@", 1)[1] != revision.runtime_digest:
        raise ValueError("The GPU runtime image must match the signed catalog digest.")
    for value in (target["model_pvc"], target["tls_secret"], target["auth_secret"], target["manifest_configmap"]):
        if not DNS_LABEL.fullmatch(value):
            raise ValueError("Use Kubernetes DNS labels for GPU volume and Secret names.")
    autoscaling = target.get("autoscaling")
    if autoscaling is not None and (not isinstance(autoscaling, dict) or "replicas" in target):
        raise ValueError("Configure either fixed replicas or GPU worker autoscaling.")
    replicas = target.get("replicas", 1)
    if type(replicas) is not int or not 1 <= replicas <= 16:
        raise ValueError("Set GPU worker replicas between 1 and 16.")
    labels = {"app": name}
    args = ["/model", "--served-model-name", revision.served_model, "--host", "0.0.0.0", "--port", "8000",
            "--ssl-certfile", "/tls/tls.crt", "--ssl-keyfile", "/tls/tls.key"]
    if endpoint := target.get("otlp_endpoint"):
        if not endpoint.startswith("https://"):
            raise ValueError("Use a private HTTPS vLLM trace collector.")
        args.extend(["--otlp-traces-endpoint", endpoint])
    health = {"path": "/health", "port": 8000, "scheme": "HTTPS"}
    container = {
        "name": "vllm", "image": image, "command": ["vllm", "serve"], "args": args,
        "env": [
            {"name": "HOME", "value": "/tmp"},
            {"name": "VLLM_API_KEY", "valueFrom": {"secretKeyRef": {"name": target["auth_secret"], "key": "token"}}},
        ],
        "ports": [{"name": "serving", "containerPort": 8000}],
        "resources": {"requests": {"cpu": "2", "memory": "12Gi", "nvidia.com/gpu": "1"},
                      "limits": {"cpu": "4", "memory": "24Gi", "nvidia.com/gpu": "1"}},
        "startupProbe": {"httpGet": health, "periodSeconds": 10, "failureThreshold": 90},
        "readinessProbe": {"httpGet": health, "periodSeconds": 5},
        "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
        "volumeMounts": [
            {"name": "model", "mountPath": "/model", "readOnly": True},
            {"name": "tls", "mountPath": "/tls", "readOnly": True},
            {"name": "memory", "mountPath": "/dev/shm"},
        ],
    }
    pod = {"automountServiceAccountToken": False, "nodeSelector": {"private-inference-gpu": "true"},
           "tolerations": [{"key": "nvidia.com/gpu", "operator": "Exists", "effect": "NoSchedule"}],
           "securityContext": {"runAsNonRoot": True, "runAsUser": 10001, "fsGroup": 10001,
                               "seccompProfile": {"type": "RuntimeDefault"}},
           "containers": [container], "initContainers": [{
               "name": "verify-model", "image": gateway_image, "command": ["python", "-m", "rehearsal.model_manifest"],
               "args": ["/model", "--runtime-image", image, "--verify", "/manifest/model.json",
                        "--manifest-digest", revision.model_digest],
               "volumeMounts": [
                   {"name": "model", "mountPath": "/model", "readOnly": True},
                   {"name": "manifest", "mountPath": "/manifest", "readOnly": True},
               ],
               "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
                                   "capabilities": {"drop": ["ALL"]}},
           }], "volumes": [
               {"name": "manifest", "configMap": {"name": target["manifest_configmap"]}},
               {"name": "model", "persistentVolumeClaim": {"claimName": target["model_pvc"], "readOnly": True}},
               {"name": "tls", "secret": {"secretName": target["tls_secret"], "defaultMode": 416}},
               {"name": "memory", "emptyDir": {"medium": "Memory", "sizeLimit": "4Gi"}},
           ]}
    if autoscaling is not None:
        autoscaler = gpu_autoscaler(namespace, name, autoscaling)
        yield autoscaler
        replicas = autoscaler["spec"]["minReplicas"]
    if replicas > 1:
        pod["topologySpreadConstraints"] = [{
            "maxSkew": 1, "topologyKey": "topology.kubernetes.io/zone", "whenUnsatisfiable": "ScheduleAnyway",
            "labelSelector": {"matchLabels": labels},
        }]
        yield object_for("PodDisruptionBudget", name, namespace, "policy/v1",
                         spec={"maxUnavailable": 1, "selector": {"matchLabels": labels}})
    deployment = {"selector": {"matchLabels": labels}, "template": {"metadata": {"labels": labels}, "spec": pod}}
    if autoscaling is None:
        deployment["replicas"] = replicas
    yield object_for("Deployment", name, namespace, "apps/v1", spec=deployment)
    yield object_for("Service", name, namespace, spec={
        "type": "ClusterIP", "selector": labels, "ports": [{"name": "https", "port": 443, "targetPort": 8000}],
    })
    yield object_for("NetworkPolicy", name, namespace, "networking.k8s.io/v1", spec={
        "podSelector": {"matchLabels": labels}, "policyTypes": ["Ingress"],
        "ingress": [{"from": [{"podSelector": {"matchLabels": {"app": "managed-inference"}}}],
                     "ports": [{"protocol": "TCP", "port": 8000}]}],
    })


def render(raw, signature, public_key, *, namespace, image, targets, origin, budget=None, billing_pvc=None,
           evidence_deployment=None, audit_pvc=None):
    verify_catalog(raw, public_key, signature)
    config = PlatformConfig.model_validate_json(raw)
    if not config.metrics_reader_only or any(not item.upstream_token_env for item in config.revisions):
        raise ValueError("Configure dedicated metrics-reader access and authenticated model endpoints.")
    origin = validated_origin(origin)
    if not origin.startswith("https://"):
        raise ValueError("Use an approved private HTTPS gateway origin.")
    yaml = render_bundle(config, namespace=namespace, image=image)
    yaml = yaml.replace(f"  platform.json: {json.dumps(config.model_dump_json())}",
                        f"  platform.json: {json.dumps(raw.decode())}", 1)
    yaml = yaml.replace("  replicas: 1\n  strategy:\n    type: Recreate",
                        "  replicas: 2\n  strategy:\n    type: RollingUpdate\n    rollingUpdate: {maxUnavailable: 0, maxSurge: 1}", 1)
    yaml = yaml.replace("      automountServiceAccountToken: false", """      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector: {matchLabels: {app: managed-inference}}
      automountServiceAccountToken: false""", 1)
    yaml = yaml.replace("            - {name: PLATFORM_STATE_DB, value: /var/lib/private-inference/releases.sqlite3}",
                        f"""            - {{name: PLATFORM_REQUIRE_SHARED_STATE, value: "1"}}
            - {{name: PLATFORM_REQUIRE_SIGNED_CATALOG, value: "1"}}
            - {{name: PLATFORM_CATALOG_PUBLIC_KEY, value: /etc/inference-trust/catalog.pem}}
            - {{name: PLATFORM_UPSTREAM_CA_BUNDLE, value: /etc/inference-trust/upstream-ca.pem}}
            - {{name: PLATFORM_CATALOG_SIGNATURE, value: {json.dumps(signature)}}}""", 1)
    yaml = yaml.replace("            - {name: release-state, mountPath: /var/lib/private-inference}",
                        "            - {name: trust, mountPath: /etc/inference-trust, readOnly: true}", 1)
    yaml = yaml.replace("        - name: release-state\n          persistentVolumeClaim: {claimName: managed-inference-state}",
                        "        - name: trust\n          secret: {secretName: managed-inference-trust}", 1)

    quality_args = ["rehearsal.quality_cycle", "--origin", origin, "--minimum-en", config.minimum_en,
                    "--minimum-ar", config.minimum_ar]
    for category, minimum in sorted(config.category_minima.items()):
        quality_args.extend((f"--minimum-{category}", minimum))

    objects = [
        object_for("PodDisruptionBudget", "managed-inference", namespace, "policy/v1", spec={
            "minAvailable": 1, "selector": {"matchLabels": {"app": "managed-inference"}},
        }),
        cron(namespace, "inference-quality", image, quality_args, "inference-quality-credentials", "*/30 * * * *"),
    ]
    revisions = {revision.name: revision for revision in config.revisions}
    if set(targets) - revisions.keys():
        raise ValueError("GPU targets must be in the signed serving catalog.")
    for name, target in targets.items():
        objects.extend(gpu_objects(namespace, image, revisions[name], target))
    if billing_pvc:
        if not DNS_LABEL.fullmatch(billing_pvc) or budget is None:
            raise ValueError("Configure a billing PVC and an approved budget together.")
        args = ["rehearsal.production_checks", "cost"]
        if evidence_deployment:
            Deployment = TypeAdapter(DeploymentName)
            evidence_deployment = Deployment.validate_python(evidence_deployment)
            args = ["rehearsal.collect_cost", "--origin", origin, "--revision", config.code_revision,
                    "--deployment", evidence_deployment]
        args += ["--billing", "/billing/billing.json", "--budget", budget]
        objects.append(cron(namespace, "inference-budget", image, args, "inference-budget-config",
                            "15 3 * * *", billing_pvc))
    elif evidence_deployment or budget is not None:
        raise ValueError("Configure a billing PVC before enabling the budget publisher.")
    if audit_pvc:
        if not DNS_LABEL.fullmatch(audit_pvc):
            raise ValueError("Use a DNS label for the approved independent audit PVC.")
        objects.append(cron(namespace, "inference-audit", image,
                            ["rehearsal.audit_ship", "--origin", origin, "--archive", "/audit"],
                            "inference-audit-credentials", "*/10 * * * *", audit_pvc,
                            mount_path="/audit", read_only=False))
    return yaml + "".join("---\n" + json.dumps(item, indent=2) + "\n" for item in objects)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("config", "signature", "public-key", "gpu-targets"):
        parser.add_argument("--" + arg, required=True, type=Path)
    for arg in ("namespace", "image", "origin"):
        parser.add_argument("--" + arg, required=True)
    parser.add_argument("--budget")
    parser.add_argument("--billing-pvc")
    parser.add_argument("--evidence-deployment")
    parser.add_argument("--audit-pvc")
    args = parser.parse_args()
    try:
        print(render(args.config.read_bytes(), args.signature.read_text().strip(), args.public_key, namespace=args.namespace,
                     image=args.image, targets=json.loads(args.gpu_targets.read_text()), origin=args.origin,
                     budget=args.budget, billing_pvc=args.billing_pvc, evidence_deployment=args.evidence_deployment,
                     audit_pvc=args.audit_pvc), end="")
    except (OSError, TypeError, ValueError, KeyError) as error:
        parser.exit(2, f"Cannot render enterprise staging ({type(error).__name__}): {error}\n")


if __name__ == "__main__":
    main()
