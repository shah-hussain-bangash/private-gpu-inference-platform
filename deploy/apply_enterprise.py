"""Render the signed deployment, run admission checks and optionally apply to an approved context."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

from deploy.enterprise_stage import render
from platform_local.managed_gateway import PlatformConfig


def deploy(args):
    if args.offline_check and args.apply:
        raise ValueError("An offline check cannot apply a deployment.")
    if not args.offline_check and not args.context:
        raise ValueError("Supply the Kubernetes context for the server-side dry run or apply.")
    raw = args.config.read_bytes()
    config = PlatformConfig.model_validate_json(raw)
    if config.code_revision != args.expected_revision:
        raise ValueError("The signed catalog must target the approved Git revision.")
    targets = json.loads(args.gpu_targets.read_text())
    manifest = render(raw, args.signature.read_text().strip(), args.public_key,
                      namespace=args.namespace, image=args.image, targets=targets, origin=args.origin,
                      budget=args.budget, billing_pvc=args.billing_pvc, evidence_deployment=args.evidence_deployment,
                      audit_pvc=args.audit_pvc)
    if args.offline_check:
        return {"mode": "offline-check", "revision": config.code_revision, "namespace": args.namespace,
                "workers": sorted(targets), "manifest_sha256": sha256(manifest.encode("utf-8")).hexdigest()}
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
    for arg in ("namespace", "image", "origin", "expected-revision"):
        parser.add_argument("--" + arg, required=True)
    parser.add_argument("--context", help="Required for server-side dry runs and applies.")
    parser.add_argument("--budget")
    parser.add_argument("--billing-pvc")
    parser.add_argument("--evidence-deployment")
    parser.add_argument("--audit-pvc")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--offline-check", action="store_true", help="Verify and render the signed bundle without Kubernetes.")
    args = parser.parse_args()
    if not args.offline_check and not args.context:
        parser.error("--context is required unless --offline-check is selected.")
    try:
        print(json.dumps(deploy(args)))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Enterprise deployment failed ({type(error).__name__}). Review cluster events and deployment access.\n")


if __name__ == "__main__":
    main()
