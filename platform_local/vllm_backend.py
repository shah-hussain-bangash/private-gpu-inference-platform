"""Connect one operator-configured vLLM origin to the inference gateway."""

import json
import os
import re
import ssl
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

import httpx

from platform_local.gateway import GenerationRequest, create_app
from platform_local.worker_manifest import GenerationProfile


EVENT_LINE_LIMIT = 65_536
WORKER_IDENTITY_HEADER = "X-Worker-Identity"
WORKER_IDENTITY_PATTERN = re.compile(r"sha256:[a-f0-9]{64}")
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
        expected_worker_identity: str | None = None,
        generation_profile: GenerationProfile | None = None,
    ):
        if expected_worker_identity is not None and not WORKER_IDENTITY_PATTERN.fullmatch(expected_worker_identity):
            raise ValueError("Worker identity must be a lowercase SHA-256 pin.")
        self.expected_worker_identity = expected_worker_identity
        self.generation_profile = generation_profile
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

    def check_worker_identity(self, response: httpx.Response) -> None:
        """Check a self-reported worker declaration, not loaded-artifact attestation."""
        if self.expected_worker_identity is not None:
            values = response.headers.get_list(WORKER_IDENTITY_HEADER)
            if values != [self.expected_worker_identity]:
                raise ValueError("Upstream worker identity was missing or did not match.")

    async def json_response(self, client, method, path, **kwargs):
        async with client.stream(method, path, **kwargs) as response:
            response.raise_for_status()
            self.check_worker_identity(response)
            body = bytearray()
            async for chunk in response.aiter_bytes():
                if len(body) + len(chunk) > 1_048_576:
                    raise ValueError("Upstream metadata exceeded the byte limit.")
                body.extend(chunk)
            return json.loads(body)

    async def ready(self) -> bool:
        try:
            async with self.client() as client, client.stream("GET", "/health") as response:
                if not response.is_success:
                    return False
                self.check_worker_identity(response)
            async with self.client() as client:
                catalog = await self.json_response(client, "GET", "/v1/models")
                return any(row.get("id") == self.model for row in catalog.get("data", []))
        except (httpx.HTTPError, ValueError, AttributeError, TypeError):
            return False

    async def count_prompt_tokens(self, request: GenerationRequest) -> int:
        if self.generation_profile is not None:
            self.generation_profile.check_request(request)
        async with self.client() as client:
            result = await self.json_response(client, "POST", "/tokenize", json={
                "model": self.model, "messages": [message.model_dump() for message in request.messages],
                "add_generation_prompt": True,
            })
            count = result["count"]
            if type(count) is not int or count < 0:
                raise ValueError("Invalid tokenizer count.")
            return count

    async def __call__(self, request: GenerationRequest) -> AsyncIterator[str]:
        if self.generation_profile is not None:
            self.generation_profile.check_request(request)
        payload = {
            "model": self.model,
            "messages": [message.model_dump() for message in request.messages],
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "top_p": request.top_p,
            "stream_options": {"include_usage": True},
            "stream": True,
        }
        if self.generation_profile is not None:
            payload["seed"] = self.generation_profile.seed
        if self.grammar is not None:
            payload["grammar"] = self.grammar
        finished = False
        async with self.client() as client, client.stream("POST", "/v1/chat/completions", json=payload) as response:
            response.raise_for_status()
            self.check_worker_identity(response)
            async for event in event_data(response):
                if event == "[DONE]":
                    if not finished:
                        raise ValueError("Upstream completed without a supported finish reason.")
                    return
                message = json.loads(event)
                if "error" in message:
                    raise ValueError("Upstream generation failed.")
                if usage := message.get("usage"):
                    keys = ("prompt_tokens", "completion_tokens", "total_tokens")
                    if any(type(usage.get(key)) is not int or usage[key] < 0 for key in keys):
                        raise ValueError("Invalid upstream usage.")
                    if usage["total_tokens"] != usage["prompt_tokens"] + usage["completion_tokens"]:
                        raise ValueError("Inconsistent upstream usage.")
                    request._usage = {key: usage[key] for key in keys}
                for choice in message["choices"]:
                    if choice["index"] != 0:
                        raise ValueError("Unexpected upstream choice.")
                    content = choice["delta"].get("content")
                    if content is not None:
                        if not isinstance(content, str):
                            raise ValueError("Unexpected upstream content.")
                        if content:
                            yield content
                    if choice.get("finish_reason") in {"stop", "length"}:
                        request._finish_reason = choice["finish_reason"]
                        finished = True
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
