"""Connect one operator-configured vLLM origin to the inference gateway."""

import json
import os
import ssl
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

import httpx

from platform_local.gateway import GenerationRequest, create_app


EVENT_LINE_LIMIT = 65_536
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}


def validated_origin(value: str) -> str:
    url = urlsplit(value)
    loopback_http = url.scheme == "http" and url.hostname in LOOPBACK_HOSTS
    if (
        not url.hostname
        or (url.scheme != "https" and not loopback_http)
        or url.username is not None
        or url.password is not None
        or url.path not in {"", "/"}
        or url.query
        or url.fragment
    ):
        raise ValueError("Use an HTTPS origin or loopback HTTP, without credentials, path or query.")
    return f"{url.scheme}://{url.netloc}"


async def event_data(response: httpx.Response) -> AsyncIterator[str]:
    """Read the single-line data events used by vLLM and the local gateway."""
    if response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "text/event-stream":
        raise ValueError("Expected an event-stream response.")
    pending = bytearray()
    async for chunk in response.aiter_bytes():
        for index, line in enumerate(chunk.split(b"\n")):
            if index:
                if pending.startswith(b"data:"):
                    yield pending[5:].decode("utf-8").strip()
                pending.clear()
            if len(pending) + len(line) > EVENT_LINE_LIMIT:
                raise ValueError("Event-stream line exceeded the byte limit.")
            pending.extend(line)
    if pending.startswith(b"data:"):
        raise ValueError("Incomplete event-stream line.")


class VllmBackend:
    def __init__(
        self, origin: str, model: str, token: str | None = None, *, grammar: str | None = None, transport=None, ca_bundle: str | None = None,
    ):
        self.origin = validated_origin(origin)
        self.model = model.strip()
        if not self.model:
            raise ValueError("Specify the operator-approved vLLM model name.")
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.grammar = grammar
        self.transport = transport
        self.verify = ssl.create_default_context(cafile=ca_bundle) if ca_bundle else True
        self.instrument_client = None

    def client(self) -> httpx.AsyncClient:
        client = httpx.AsyncClient(
            base_url=self.origin, headers=self.headers, transport=self.transport,
            follow_redirects=False, trust_env=False, timeout=5, verify=self.verify,
        )
        if self.instrument_client:
            self.instrument_client(client)
        return client

    async def ready(self) -> bool:
        async with self.client() as client, client.stream("GET", "/health") as response:
            return response.is_success

    async def __call__(self, request: GenerationRequest) -> AsyncIterator[str]:
        payload = {
            "model": self.model,
            "messages": [message.model_dump() for message in request.messages],
            "max_tokens": request.max_tokens,
            "temperature": 0,
            "stream": True,
        }
        if self.grammar is not None:
            payload["grammar"] = self.grammar
        finished = False
        async with self.client() as client, client.stream("POST", "/v1/chat/completions", json=payload) as response:
            response.raise_for_status()
            async for event in event_data(response):
                if event == "[DONE]":
                    if not finished:
                        raise ValueError("Upstream completed without a supported finish reason.")
                    return
                message = json.loads(event)
                if "error" in message:
                    raise ValueError("Upstream generation failed.")
                choices = message["choices"]
                if not isinstance(choices, list) or len(choices) > 1:
                    raise ValueError("Expected one upstream completion choice.")
                if not choices:
                    continue
                if finished:
                    raise ValueError("Upstream emitted a choice after its finish signal.")
                choice = choices[0]
                if (
                    not isinstance(choice, dict)
                    or type(choice.get("index")) is not int
                    or choice["index"] != 0
                    or not isinstance(choice.get("delta"), dict)
                ):
                    raise ValueError("Invalid upstream completion choice.")
                content = choice["delta"].get("content")
                if content is not None and not isinstance(content, str):
                    raise ValueError("Unexpected upstream content.")
                reason = choice.get("finish_reason")
                if reason is not None:
                    if not isinstance(reason, str) or reason not in {"stop", "length"}:
                        raise ValueError("Unsupported upstream finish reason.")
                    finished = True
                if content:
                    yield content
        raise ValueError("Upstream event stream ended early.")


def create_vllm_app():
    backend = VllmBackend(
        os.environ["VLLM_ORIGIN"], os.environ["VLLM_MODEL"], os.environ.get("VLLM_UPSTREAM_TOKEN"),
    )
    return create_app(
        backend=backend, readiness_check=backend.ready, release_token="",
        timeout_seconds=float(os.environ.get("GATEWAY_TIMEOUT_SECONDS", "20")),
        max_concurrent=int(os.environ.get("GATEWAY_MAX_CONCURRENT", "2")),
    )
