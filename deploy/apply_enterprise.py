"""Render the signed deployment, run admission checks and optionally apply to an approved context."""

import argparse
import json
import os
from pathlib import Path
import subprocess

from deploy.enterprise_stage import render
from platform_local.managed_gateway import PlatformConfig


def deploy(args):
    raw = args.config.read_bytes()
    config = PlatformConfig.model_validate_json(raw)
    if config.code_revision != args.expected_revision:
        raise ValueError("The signed catalog must target the approved Git revision.")
    targets = json.loads(args.gpu_targets.read_text())
    manifest = render(raw, args.signature.read_text().strip(), args.public_key,
                      namespace=args.namespace, image=args.image, targets=targets, origin=args.origin,
                      budget=args.budget, billing_pvc=args.billing_pvc, evidence_deployment=args.evidence_deployment,
                      audit_pvc=args.audit_pvc)
    kubectl = ["kubectl", "--context", args.context, "--namespace", args.namespace, "--request-timeout=30s"]
    apply = [*kubectl, "apply", "--server-side", "--field-manager=gpuops-release", "-f", "-"]
    subprocess.run([*apply, "--dry-run=server"], input=manifest, text=True, check=True, timeout=180,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if not args.apply:
        return {"mode": "server-dry-run", "revision": config.code_revision}
    if os.environ.get("PLATFORM_APPROVED_KUBE_CONTEXT") != args.context:
        raise ValueError("Applying requires the explicitly approved staging kube context.")
    subprocess.run(apply, input=manifest, text=True, check=True, timeout=180,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    for name in sorted(targets):
        subprocess.run([*kubectl, "rollout", "status", "deployment/model-" + name, "--timeout=15m"],
                       check=True, timeout=920, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    subprocess.run([*kubectl, "rollout", "status", "deployment/managed-inference", "--timeout=10m"],
                   check=True, timeout=620, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return {"mode": "applied-and-ready", "revision": config.code_revision, "workers": sorted(targets)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("config", "signature", "public-key", "gpu-targets"):
        parser.add_argument("--" + arg, required=True, type=Path)
    for arg in ("namespace", "image", "origin", "context", "expected-revision"):
        parser.add_argument("--" + arg, required=True)
    parser.add_argument("--budget")
    parser.add_argument("--billing-pvc")
    parser.add_argument("--evidence-deployment")
    parser.add_argument("--audit-pvc")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(deploy(args)))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Enterprise deployment failed ({type(error).__name__}). Review cluster events and deployment access.\n")


if __name__ == "__main__":
    main()
