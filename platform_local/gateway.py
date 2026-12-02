import asyncio
import hmac
import json
import logging
import os
from collections import Counter
from collections.abc import AsyncIterator, Callable
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError


LOG = logging.getLogger("platform_local.gateway")
BODY_LIMIT = 16_384


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    role: Literal["user", "assistant", "system"]
    content: str = Field(min_length=1, max_length=4096)


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    model: Literal["local-test"]
    messages: list[Message] = Field(min_length=1, max_length=8)
    max_tokens: int = Field(default=32, ge=1, le=128)
    stream: bool = False


Backend = Callable[[GenerationRequest], AsyncIterator[str]]


async def deterministic_backend(request: GenerationRequest) -> AsyncIterator[str]:
    for word in ("local", "test", "response")[:request.max_tokens]:
        yield word


class BodyTooLarge(Exception):
    pass


class AdmittedStream(StreamingResponse):
    def __init__(self, body, release, **kwargs):
        super().__init__(body, **kwargs)
        self.close_body = body.aclose
        self.release = release

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            try:
                await self.close_body()
            finally:
                self.release()


async def read_generation(request: Request) -> GenerationRequest:
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > BODY_LIMIT:
            raise BodyTooLarge
        body.extend(chunk)
    return GenerationRequest.model_validate_json(body)


def create_app(
    token: str | None = None,
    backend: Backend = deterministic_backend,
    *,
    max_concurrent: int = 2,
    timeout_seconds: float = 5,
) -> FastAPI:
    secret = token if token is not None else os.environ.get("LOCAL_GATEWAY_TOKEN", "")
    if not secret:
        raise ValueError("Set LOCAL_GATEWAY_TOKEN before starting the local gateway.")
    if max_concurrent < 1 or timeout_seconds <= 0:
        raise ValueError("Concurrency and timeout must be positive.")

    expected_authorization = f"Bearer {secret}".encode()
    app = FastAPI(title="Private Inference Local Gateway", docs_url=None, redoc_url=None, openapi_url=None)
    active = 0
    outcomes: Counter[str] = Counter()

    def record(request_id: str, outcome: str) -> None:
        outcomes[outcome] += 1
        LOG.info("request_id=%s outcome=%s", request_id, outcome)

    def error(request_id: str, status: int, category: str) -> JSONResponse:
        record(request_id, category)
        headers = {"X-Request-ID": request_id}
        if status == 429:
            headers["Retry-After"] = "1"
        return JSONResponse(
            {"error": {"category": category, "request_id": request_id}},
            status_code=status,
            headers=headers,
        )

    @app.get("/healthz")
    async def health() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/readyz")
    async def ready() -> dict[str, str]:
        return {"status": "local-test-backend"}

    @app.get("/metrics")
    async def metrics(request: Request):
        if not hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected_authorization):
            return error(uuid4().hex, 401, "unauthorized")
        return {"active": active, "outcomes": dict(outcomes)}

    @app.post("/v1/chat/completions")
    async def generate(request: Request):
        nonlocal active
        request_id = uuid4().hex
        if not hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected_authorization):
            return error(request_id, 401, "unauthorized")
        try:
            generation = await asyncio.wait_for(read_generation(request), timeout_seconds)
        except BodyTooLarge:
            return error(request_id, 413, "body_too_large")
        except ValidationError:
            return error(request_id, 400, "invalid_request")
        except TimeoutError:
            return error(request_id, 408, "body_timeout")

        if active >= max_concurrent:
            return error(request_id, 429, "capacity_exceeded")
        active += 1

        def release() -> None:
            nonlocal active
            active -= 1

        async def events():
            loop = asyncio.get_running_loop()
            deadline = loop.time() + timeout_seconds
            terminal = "cancelled"
            source = None
            try:
                source = aiter(backend(generation))
                for _ in range(generation.max_tokens):
                    remaining = deadline - loop.time()
                    if remaining <= 0:
                        raise TimeoutError
                    try:
                        delta = await asyncio.wait_for(anext(source), remaining)
                    except StopAsyncIteration:
                        break
                    yield "delta", delta
                terminal = "completed"
            except TimeoutError:
                terminal = "generation_timeout"
            except Exception:
                terminal = "backend_failure"
            finally:
                try:
                    if source is not None:
                        close = getattr(source, "aclose", None)
                        if close is not None:
                            await close()
                finally:
                    record(request_id, terminal)
            yield terminal, None

        if generation.stream:
            async def stream():
                iterator = events()
                try:
                    async for kind, delta in iterator:
                        event = {"request_id": request_id, "type": kind}
                        if delta is not None:
                            event["delta"] = delta
                        yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                finally:
                    await iterator.aclose()

            return AdmittedStream(
                stream(), release, media_type="text/event-stream", headers={"X-Request-ID": request_id}
            )

        deltas = []
        try:
            async for kind, delta in events():
                if delta is not None:
                    deltas.append(delta)
        finally:
            release()
        if kind != "completed":
            status = 504 if kind == "generation_timeout" else 502
            return JSONResponse(
                {"error": {"category": kind, "request_id": request_id}},
                status_code=status,
                headers={"X-Request-ID": request_id},
            )
        return JSONResponse(
            {"request_id": request_id, "model": generation.model, "result": " ".join(deltas)},
            headers={"X-Request-ID": request_id},
        )

    return app
