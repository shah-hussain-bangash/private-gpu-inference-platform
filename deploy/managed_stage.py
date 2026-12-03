"""Render an immutable staging gateway bundle for an existing private Kubernetes cluster."""

import argparse
import json
from pathlib import Path

from deploy.render import DNS_LABEL, IMAGE_DIGEST
from platform_local.managed_gateway import PlatformConfig


TEMPLATE = Path(__file__).with_name("managed-gateway.k8s.yml")


def render_bundle(config: PlatformConfig, *, namespace: str, image: str) -> str:
    if not DNS_LABEL.fullmatch(namespace) or not IMAGE_DIGEST.fullmatch(image):
        raise ValueError("Use a Kubernetes namespace and a digest-pinned gateway image.")
    if any(not spec.origin.startswith("https://") for spec in config.revisions):
        raise ValueError("Staging requires approved private HTTPS serving origins.")
    if not config.workloads:
        raise ValueError("Enroll approved workload subjects before rendering staging.")
    objects = TEMPLATE.read_text().replace("REPLACE_WITH_IMMUTABLE_GATEWAY_IMAGE", image)
    objects = objects.replace("\nmetadata:\n  name:", f"\nmetadata:\n  namespace: {namespace}\n  name:")
    return f"""apiVersion: v1
kind: ConfigMap
metadata:
  name: managed-inference-config
  namespace: {namespace}
data:
  platform.json: {json.dumps(config.model_dump_json())}
---
{objects}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    try:
        conf = PlatformConfig.model_validate_json(args.config.read_bytes())
        print(render_bundle(conf, namespace=args.namespace, image=args.image), end="")
    except (OSError, ValueError) as error:
        parser.exit(2, f"Staging configuration is invalid ({type(error).__name__}). Verify required values and configuration shape.\n")


if __name__ == "__main__":
    main()
