"""Render the Kubernetes rehearsal with pinned images and existing resource names."""

import argparse
import json
import re
from pathlib import Path
from string import Template


TEMPLATE = Path(__file__).with_name("gpu-rehearsal.json")
DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
IMAGE_DIGEST = re.compile(r"[a-z0-9][a-z0-9./:_-]*@sha256:[0-9a-f]{64}")


def render(*, namespace, client_namespace, model_pvc, secret, gateway_image, vllm_image) -> dict:
    for name, value in (
        ("namespace", namespace), ("client namespace", client_namespace),
        ("model PVC", model_pvc), ("secret", secret),
    ):
        if not DNS_LABEL.fullmatch(value):
            raise ValueError(f"{name} must be a lowercase Kubernetes DNS label")
    for name, value in (("gateway image", gateway_image), ("vLLM image", vllm_image)):
        if not IMAGE_DIGEST.fullmatch(value):
            raise ValueError(f"{name} must include an immutable sha256 image digest")
    return json.loads(Template(TEMPLATE.read_text()).substitute(
        namespace=namespace, client_namespace=client_namespace, model_pvc=model_pvc,
        secret=secret, gateway_image=gateway_image, vllm_image=vllm_image,
    ))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("namespace", "client-namespace", "model-pvc", "secret", "gateway-image", "vllm-image"):
        parser.add_argument(f"--{name}", required=True)
    try:
        manifest = render(**vars(parser.parse_args()))
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
