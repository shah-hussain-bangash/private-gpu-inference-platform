import asyncio
import hmac
import json
import logging
import os
from collections import Counter
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import aclosing
from dataclasses import dataclass
from time import perf_counter
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from platform_local.workloads import SharedWorkloadLimiter, WorkloadLimiter


LOG = logging.getLogger("platform_local.gateway")
BODY_LIMIT = 16_384
OUTPUT_LIMIT = 32_768
PROBE_DELTA_LIMIT = 1024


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
    for word in ("local", " test", " response")[:request.max_tokens]:
        yield word


async def candidate_test_backend(request: GenerationRequest) -> AsyncIterator[str]:
    for word in ("candidate", " test", " response")[:request.max_tokens]:
        yield word


@dataclass(frozen=True)
class Observation:
    request_id: str
    revision: str | None
    outcome: str
    streaming: bool
    duration_ms: float
    first_delta_ms: float | None
    workload: str | None = None
    canary_generation: int | None = None


@dataclass(frozen=True)
class Revision:
    name: str
    backend: Backend


@dataclass
class LocalRelease:
    active: Revision
    generation: int = 0
    candidate_check: str = "pending"

    def snapshot(self) -> dict[str, str | int]:
        return {
            "active_revision": self.active.name,
            "generation": self.generation,
            "candidate_check": self.candidate_check,
        }


async def probe_revision(revision: Revision) -> bool:
    for prompt in ("Local release check", "اختبار الإصدار المحلي"):
        request = GenerationRequest(
            model="local-test", messages=[Message(role="user", content=prompt)], max_tokens=1,
        )
        async with aclosing(revision.backend(request)) as source:
            first = await anext(source, "")
            if not isinstance(first, str) or not first.strip():
                return False
            output_size, deltas = len(first.encode("utf-8")), 1
            if output_size > OUTPUT_LIMIT:
                return False
            async for delta in source:
                if not isinstance(delta, str):
                    return False
                deltas += 1
                output_size += len(delta.encode("utf-8"))
                if deltas > PROBE_DELTA_LIMIT or output_size > OUTPUT_LIMIT:
                    return False
    return True


class BodyTooLarge(Exception):
    pass


class AdmittedStream(StreamingResponse):
    def __init__(self, body, release, *, delivery_timeout=None, **kwargs):
        super().__init__(body, **kwargs)
        self.close_body = body.aclose
        self.release = release
        self.delivery_timeout = delivery_timeout

    async def __call__(self, scope, receive, send):
        try:
            async with asyncio.timeout(self.delivery_timeout):
                await super().__call__(scope, receive, send)
        finally:
            try:
                await self.close_body()
            finally:
                await self.release()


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
    release_token: str | None = None,
    candidate_backend: Backend = candidate_test_backend,
    readiness_check: Callable[[], Awaitable[bool]] | None = None,
    authenticate: Callable[[Request], Awaitable[bool]] | None = None,
    select_revision: Callable[[], Awaitable[Revision]] | None = None,
    route_request: Callable[[str], Awaitable[tuple[Revision, int | None]]] | None = None,
    observe: Callable[[Observation], Awaitable[None]] | None = None,
    workloads: WorkloadLimiter | None = None,
) -> FastAPI:
    secret = token if token is not None else os.environ.get("LOCAL_GATEWAY_TOKEN", "")
    if not secret and authenticate is None:
        raise ValueError("Set LOCAL_GATEWAY_TOKEN before starting the local gateway.")
    if max_concurrent < 1 or timeout_seconds <= 0:
        raise ValueError("Concurrency and timeout must be positive.")

    expected_authorization = f"Bearer {secret}".encode()
    operator_secret = release_token if release_token is not None else os.environ.get("LOCAL_RELEASE_TOKEN", "")
    if operator_secret and (operator_secret == secret or select_revision is not None or route_request is not None):
        raise ValueError("Use separate release credentials and only one release controller.")
    operator_authorization = f"Bearer {operator_secret}".encode()
    stable = Revision("local-stable", backend)
    candidate = Revision("local-candidate", candidate_backend)
    release_state = LocalRelease(stable)
    app = FastAPI(title="Private Inference Local Gateway", docs_url=None, redoc_url=None, openapi_url=None)
    active = 0
    validation_active = False
    outcomes: Counter[str] = Counter()

    def record(request_id: str, outcome: str) -> None:
        outcomes[outcome] += 1
        LOG.info("request_id=%s outcome=%s", request_id, outcome)

    def error(request_id: str, status: int, category: str, *, retry_after: int = 1) -> JSONResponse:
        record(request_id, category)
        headers = {"X-Request-ID": request_id}
        if status == 429:
            headers["Retry-After"] = str(retry_after)
        return JSONResponse(
            {"error": {"category": category, "request_id": request_id}},
            status_code=status,
            headers=headers,
        )

    async def is_application(request: Request) -> bool:
        if authenticate is not None:
            return await authenticate(request)
        return hmac.compare_digest(request.headers.get("Authorization", "").encode(), expected_authorization)

    @app.get("/healthz")
    async def health() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/readyz")
    async def ready():
        if readiness_check is None:
            return {"status": "local-test-backend"}
        try:
            if await asyncio.wait_for(readiness_check(), timeout_seconds):
                return {"status": "upstream-healthy"}
        except Exception:
            LOG.warning("upstream readiness check failed")
        return JSONResponse({"status": "upstream-unavailable"}, status_code=503)

    @app.get("/metrics")
    async def metrics(request: Request):
        if not await is_application(request):
            return error(uuid4().hex, 401, "unauthorized")
        return {"active": active, "outcomes": dict(outcomes)}

    if operator_secret:
        def is_operator(request: Request) -> bool:
            return hmac.compare_digest(request.headers.get("Authorization", "").encode(), operator_authorization)

        @app.get("/internal/releases")
        async def release_status(request: Request):
            if not is_operator(request):
                return error(uuid4().hex, 401, "unauthorized")
            return release_state.snapshot()

        @app.post("/internal/releases/{action}")
        async def change_release(action: Literal["validate", "promote", "rollback"], request: Request):
            nonlocal active, validation_active
            request_id = uuid4().hex
            if not is_operator(request):
                return error(request_id, 401, "unauthorized")
            generation = release_state.generation
            if request.headers.get("X-Release-Generation") != str(generation):
                return error(request_id, 409, "release_generation_conflict")

            if action == "validate":
                if validation_active:
                    return error(request_id, 409, "candidate_validation_in_progress")
                if release_state.active is not stable:
                    return error(request_id, 409, "candidate_already_active")
                if active >= max_concurrent:
                    return error(request_id, 429, "capacity_exceeded")
                validation_active = True
                release_state.candidate_check = "pending"
                active += 1
                try:
                    passed = await asyncio.wait_for(probe_revision(candidate), timeout_seconds)
                except Exception:
                    passed = False
                finally:
                    active -= 1
                    validation_active = False
                if release_state.generation != generation:
                    return error(request_id, 409, "release_generation_conflict")
                release_state.candidate_check = "passed" if passed else "failed"
            elif action == "promote":
                if release_state.active is not stable or release_state.candidate_check != "passed":
                    return error(request_id, 409, "candidate_not_approved")
                release_state.active = candidate
            else:
                if release_state.active is not candidate:
                    return error(request_id, 409, "no_active_candidate")
                release_state.active = stable
                release_state.candidate_check = "pending"

            release_state.generation += 1
            LOG.info(
                "request_id=%s release_action=%s active_revision=%s generation=%s candidate_check=%s",
                request_id, action, release_state.active.name, release_state.generation,
                release_state.candidate_check,
            )
            return release_state.snapshot()

    @app.post("/v1/chat/completions")
    async def generate(request: Request):
        nonlocal active
        request_id = uuid4().hex
        start = perf_counter()
        if not await is_application(request):
            return error(request_id, 401, "unauthorized")
        try:
            generation = await asyncio.wait_for(read_generation(request), timeout_seconds)
        except BodyTooLarge:
            return error(request_id, 413, "body_too_large")
        except ValidationError:
            return error(request_id, 400, "invalid_request")
        except TimeoutError:
            return error(request_id, 408, "body_timeout")

        workload = workloads.get(getattr(request.state, "workload_subject", None)) if workloads is not None else None
        if workloads is not None and workload is None:
            return error(request_id, 403, "workload_not_enrolled")

        first_delta_ms = None
        canary_generation = None
        workload_name = workload.policy.name if workload else None

        async def report(category: str, revision_name: str | None) -> None:
            if observe is not None:
                try:
                    await observe(Observation(
                        request_id, revision_name, category, generation.stream,
                        (perf_counter() - start) * 1000, first_delta_ms, workload_name, canary_generation,
                    ))
                except Exception:
                    LOG.warning("inference telemetry write failed", exc_info=False)

        if workload and generation.max_tokens > workload.policy.max_output_tokens:
            await report("workload_output_limit_exceeded", None)
            return error(request_id, 422, "workload_output_limit_exceeded")

        try:
            if route_request:
                revision, canary_generation = await route_request(request_id)
            else:
                revision = await select_revision() if select_revision is not None else release_state.active
        except Exception:
            await report("release_unavailable", None)
            return error(request_id, 503, "release_unavailable")
        if active >= max_concurrent:
            await report("capacity_exceeded", revision.name)
            return error(request_id, 429, "capacity_exceeded")
        active += 1
        if workload:
            try:
                rejected, retry_after = await workloads.admit(workload, request_id)
            except asyncio.CancelledError:
                active -= 1
                raise
            except Exception:
                active -= 1
                await report("workload_admission_unavailable", revision.name)
                return error(request_id, 503, "workload_admission_unavailable")
            if rejected:
                active -= 1
                await report(rejected, revision.name)
                return error(request_id, 429, rejected, retry_after=retry_after)
        response_headers = {"X-Request-ID": request_id, "X-Model-Revision": revision.name}

        async def release() -> None:
            nonlocal active
            active -= 1
            if workload:
                try:
                    await asyncio.shield(workloads.complete(workload, request_id))
                except Exception:
                    LOG.warning("workload lease release failed; lease will expire", exc_info=False)

        async def events():
            nonlocal first_delta_ms
            loop = asyncio.get_running_loop()
            deadline = loop.time() + timeout_seconds
            terminal = "cancelled"
            source = None
            output_size = 0
            try:
                source = aiter(revision.backend(generation))
                while True:
                    remaining = deadline - loop.time()
                    if remaining <= 0:
                        raise TimeoutError
                    try:
                        delta = await asyncio.wait_for(anext(source), remaining)
                    except StopAsyncIteration:
                        break
                    output_size += len(delta.encode("utf-8"))
                    if output_size > OUTPUT_LIMIT:
                        raise ValueError("Backend output exceeded the byte limit.")
                    if delta and first_delta_ms is None:
                        first_delta_ms = (perf_counter() - start) * 1000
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
                    await report(terminal, revision.name)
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
                stream(), release, media_type="text/event-stream", headers=response_headers,
                delivery_timeout=timeout_seconds + 5 if isinstance(workloads, SharedWorkloadLimiter) else None,
            )

        deltas = []
        try:
            async for kind, delta in events():
                if delta is not None:
                    deltas.append(delta)
        finally:
            await release()
        if kind != "completed":
            status = 504 if kind == "generation_timeout" else 502
            return JSONResponse(
                {"error": {"category": kind, "request_id": request_id}},
                status_code=status,
                headers=response_headers,
            )
        return JSONResponse(
            {"request_id": request_id, "model": generation.model, "result": "".join(deltas)},
            headers=response_headers,
        )

    return app
