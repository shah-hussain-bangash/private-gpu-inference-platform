"""Apply an optional fixed answer grammar in the synthetic llama.cpp rehearsal."""

import os
import re
from urllib.parse import urlsplit

from platform_local.gateway import create_app
from platform_local.vllm_backend import LOOPBACK_HOSTS, VllmBackend, validated_origin


ANSWER_GRAMMAR = 'root ::= [0-9]{1,6} | "P-" [0-9]{2} | "S" [0-9]{1,3} | "UNKNOWN"'
ANSWER_FORMAT = re.compile(r"[0-9]{1,6}|P-[0-9]{2}|S[0-9]{1,3}|UNKNOWN")


def create_cpu_app():
    mode = os.environ["CPU_OUTPUT_MODE"]
    if mode not in {"unconstrained", "grammar"}:
        raise ValueError("Select unconstrained or grammar for the CPU rehearsal.")
    origin = validated_origin(os.environ["VLLM_ORIGIN"])
    if urlsplit(origin).hostname not in LOOPBACK_HOSTS:
        raise ValueError("The synthetic CPU rehearsal requires a loopback model server.")
    backend = VllmBackend(
        origin, os.environ["VLLM_MODEL"], grammar=ANSWER_GRAMMAR if mode == "grammar" else None,
    )
    return create_app(backend=backend, readiness_check=backend.ready, release_token="", timeout_seconds=20)
