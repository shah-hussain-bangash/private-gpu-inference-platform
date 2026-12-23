import asyncio
import hmac
import json
import logging
import os
from collections import Counter
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import aclosing
from dataclasses import dataclass
from time import perf_counter, time
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, PrivateAttr, ValidationError

from platform_local.workloads import WorkloadLimiter
from platform_local.usage_integrity import validated_usage
from platform_local.task_contract import CLARIFICATIONS, CONTRACT_DIGEST, CONTRACT_VERSION, TaskCompletionRequest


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

    model: str = Field(min_length=1, max_length=63, pattern=r"^[a-z0-9][a-z0-9-]*$")
    messages: list[Message] = Field(min_length=1, max_length=8)
    max_tokens: int = Field(default=32, ge=1, le=128, validation_alias=AliasChoices("max_tokens", "max_completion_tokens"))
    stream: bool = False
    temperature: float = Field(default=0, ge=0, le=2)
    top_p: float = Field(default=1, gt=0, le=1)
    stream_options: dict[Literal["include_usage"], bool] | None = None
    _usage: dict[str, int] | None = PrivateAttr(default=None)
    _finish_reason: str = PrivateAttr(default="stop")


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
    usage: dict[str, int] | None = None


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
            nonempty = False
            output_size = deltas = 0
            async for delta in source:
                if not isinstance(delta, str):
                    return False
                deltas += 1
                output_size += len(delta.encode("utf-8"))
                if deltas > PROBE_DELTA_LIMIT or output_size > OUTPUT_LIMIT:
                    return False
                nonempty = nonempty or bool(delta.strip())
            if not nonempty or request._finish_reason not in {"stop", "length"}:
                return False
            validated_usage(request._usage)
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


async def read_generation(request: Request, request_model=GenerationRequest):
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > BODY_LIMIT:
            raise BodyTooLarge
        body.extend(chunk)
    return TaskCompletionRequest.from_wire(body) if request_model is TaskCompletionRequest else request_model.model_validate_json(body)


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
    public_model: str = "local-test",
    model_routes: dict[str, Revision] | None = None,
    context_limits: dict[str, int] | None = None,
    output_limits: dict[str, int] | None = None,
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
    tokenizing = 0
    outcomes: Counter[str] = Counter()
    from platform_local.service_metrics import ServiceMetrics
    service_metrics = ServiceMetrics()
    app.state.service_metrics = service_metrics
    model_routes = dict(model_routes or {})
    context_limits = dict(context_limits or {})
    output_limits = dict(output_limits or {})

    def record(request_id: str, outcome: str) -> None:
        outcomes[outcome] += 1
        LOG.info("request_id=%s outcome=%s", request_id, outcome)

    def error(request_id: str, status: int, category: str, *, retry_after: int = 1, guidance=None) -> JSONResponse:
        record(request_id, category)
        headers = {"X-Request-ID": request_id}
        if status == 429:
            headers["Retry-After"] = str(retry_after)
        return JSONResponse(
            {"error": {"category": category, "request_id": request_id, "message": category,
                       "code": category, "type": "server_error" if status >= 500 else "invalid_request_error",
                       **(guidance or {})}},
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
            result = await asyncio.wait_for(readiness_check(), timeout_seconds)
            if result is True:
                return {"status": "upstream-healthy"}
            if type(result) is not bool:
                LOG.warning("upstream readiness check returned non-boolean")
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

    @app.get("/v1/models")
    async def models(request: Request):
        if not await is_application(request):
            return error(uuid4().hex, 401, "unauthorized")
        if workloads:
            await workloads.refresh()
        workload = workloads.get(getattr(request.state, "workload_subject", None)) if workloads else None
        if workloads and workload is None:
            return error(uuid4().hex, 403, "workload_not_enrolled")
        names = sorted({public_model, *model_routes})
        if workload and workload.policy.allowed_models is not None:
            names = [name for name in names if name in workload.policy.allowed_models]
        return {"object": "list", "data": [
            {"id": name, "object": "model", "created": 0, "owned_by": "private-platform"}
            for name in names
        ]}

    @app.get("/v1/models/{model_id}")
    async def model(request: Request, model_id: str):
        catalog = await models(request)
        if isinstance(catalog, JSONResponse):
            return catalog
        for item in catalog["data"]:
            if item["id"] == model_id:
                return item
        return error(uuid4().hex, 404, "model_not_found")

    @app.post("/v1/tasks/completions")
    @app.post("/v1/chat/completions")
    async def generate(request: Request):
        nonlocal active, tokenizing
        request_id = uuid4().hex
        start = perf_counter()
        if not await is_application(request):
            return error(request_id, 401, "unauthorized")
        task_request = None
        try:
            task_mode = request.url.path.endswith('/v1/tasks/completions')
            incoming = await asyncio.wait_for(read_generation(request,TaskCompletionRequest if task_mode else GenerationRequest), timeout_seconds)
        except BodyTooLarge:
            return error(request_id, 413, "body_too_large")
        except (ValidationError,ValueError):
            return error(request_id, 400, "invalid_request")
        except TimeoutError:
            return error(request_id, 408, "body_timeout")

        if workloads:
            await workloads.refresh()
        workload = workloads.get(getattr(request.state, "workload_subject", None)) if workloads is not None else None
        if workloads is not None and workload is None:
            return error(request_id, 403, "workload_not_enrolled")
        if task_mode:
            task_request = incoming
            if workload is None or not workload.policy.allowed_tasks:
                return error(request_id,403,'task_not_allowed')
            clarification = task_request.clarification()
            if clarification is not None:
                guidance = None
                if clarification in CLARIFICATIONS:
                    en,ar = CLARIFICATIONS[clarification]
                    guidance = dict(message_en=en,message_ar=ar,allowed_tasks=workload.policy.allowed_tasks)
                return error(request_id,422,clarification,guidance=guidance)
            if task_request.task not in workload.policy.allowed_tasks:
                return error(request_id,403,'task_not_allowed')
            generation = GenerationRequest.model_validate(task_request.generation_payload())
        else:
            generation = incoming
            if workload and workload.policy.require_task_contract:
                return error(request_id,403,'task_contract_required')
        legacy_requested = generation.model == "local-test"
        if legacy_requested:
            generation.model = public_model
        if generation.model != public_model and generation.model not in model_routes:
            return error(request_id, 404, "model_not_found")
        if workload and workload.policy.allowed_models is not None and generation.model not in workload.policy.allowed_models:
            return error(request_id, 403, "model_not_allowed")
        standard = task_mode or request.headers.get("X-Inference-Protocol") == "openai" or not legacy_requested
        created = int(time())
        completion_id = "chatcmpl-" + request_id
        first_delta_ms = None
        canary_generation = None
        workload_name = workload.policy.name if workload else None

        async def report(category: str, revision_name: str | None) -> None:
            service_metrics.observe(category, (perf_counter() - start) * 1000, first_delta_ms, generation._usage)
            if observe is not None:
                try:
                    await observe(Observation(
                        request_id, revision_name, category, generation.stream,
                        (perf_counter() - start) * 1000, first_delta_ms, workload_name, canary_generation, generation._usage,
                    ))
                except Exception:
                    LOG.warning("inference telemetry write failed", exc_info=False)

        if workload and generation.max_tokens > workload.policy.max_output_tokens:
            await report("workload_output_limit_exceeded", None)
            return error(request_id, 422, "workload_output_limit_exceeded")

        try:
            if generation.model in model_routes:
                revision = model_routes[generation.model]
            elif route_request:
                revision, canary_generation = await route_request(request_id)
            else:
                revision = await select_revision() if select_revision is not None else release_state.active
        except Exception:
            await report("release_unavailable", None)
            return error(request_id, 503, "release_unavailable")
        reserved_tokens = 0
        prompt_tokens = None
        completed = False
        if generation.max_tokens > output_limits.get(generation.model, 128):
            await report("model_output_limit_exceeded", revision.name)
            return error(request_id, 422, "model_output_limit_exceeded")
        if generation.model in context_limits or (workload and (workload.policy.tokens_per_minute is not None or workload.policy.tokens_per_day is not None)):
            if active + tokenizing >= max_concurrent:
                await report("capacity_exceeded", revision.name)
                return error(request_id, 429, "capacity_exceeded")
            tokenizing += 1
            try:
                prompt_tokens = await asyncio.wait_for(revision.backend.count_prompt_tokens(generation), timeout_seconds)
                if type(prompt_tokens) is not int or prompt_tokens < 0:
                    raise ValueError("Invalid prompt token count.")
            except Exception:
                await report("tokenizer_unavailable", revision.name)
                return error(request_id, 503, "tokenizer_unavailable")
            finally:
                tokenizing -= 1
            reserved_tokens = prompt_tokens + generation.max_tokens
            if reserved_tokens > context_limits.get(generation.model, 2**31):
                await report("context_length_exceeded", revision.name)
                return error(request_id, 422, "context_length_exceeded")
        if active >= max_concurrent:
            await report("capacity_exceeded", revision.name)
            return error(request_id, 429, "capacity_exceeded")
        active += 1
        if workload:
            try:
                rejected, retry_after = await workloads.admit(
                    workload, request_id, reserved_tokens=reserved_tokens if (
                        workload.policy.tokens_per_minute is not None or workload.policy.tokens_per_day is not None
                    ) else 0,
                )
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
        if task_request is not None:
            response_headers.update({'X-Inference-Task':task_request.task,'X-Task-Contract':CONTRACT_VERSION,
                                     'X-Task-Contract-SHA256':CONTRACT_DIGEST,
                                     'X-Response-Language':task_request.response_language,
                                     'X-Task-Quality-Status':'unaccepted'})

        async def release() -> None:
            nonlocal active
            active -= 1
            if workload:
                try:
                    await asyncio.shield(workloads.complete(
                        workload, request_id,
                        actual_tokens=generation._usage["total_tokens"] if completed and generation._usage else None,
                    ))
                except Exception:
                    LOG.warning("workload lease release failed; lease will expire", exc_info=False)

        async def events():
            nonlocal first_delta_ms, completed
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
                reported_usage = generation._usage
                generation._usage = None
                generation._usage = validated_usage(reported_usage, prompt_tokens)
                terminal = "completed"
                completed = True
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
                    if not completed:
                        generation._usage = None
                    record(request_id, terminal)
                    await report(terminal, revision.name)
            yield terminal, None

        def chunk(delta, finish=None, *, usage_only=False):
            event = {"id": completion_id, "object": "chat.completion.chunk", "created": created,
                     "model": generation.model, "choices": [] if usage_only else [
                         {"index": 0, "delta": delta, "finish_reason": finish}
                     ]}
            if generation.stream_options and generation.stream_options.get("include_usage"):
                event["usage"] = generation._usage if usage_only else None
            return "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"

        if generation.stream:
            async def stream():
                iterator = events()
                try:
                    if standard:
                        yield chunk({"role": "assistant"})
                    async for kind, delta in iterator:
                        if standard:
                            if delta is not None:
                                yield chunk({"content": delta})
                            elif kind == "completed":
                                yield chunk({}, generation._finish_reason)
                                if generation.stream_options and generation.stream_options.get("include_usage"):
                                    yield chunk({}, usage_only=True)
                                yield "data: [DONE]\n\n"
                            else:
                                yield "data: " + json.dumps({"error": {
                                    "message": kind, "type": "server_error", "code": kind,
                                    "request_id": request_id,
                                }}) + "\n\n"
                        else:
                            event = {"request_id": request_id, "type": kind}
                            if delta is not None:
                                event["delta"] = delta
                            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                finally:
                    await iterator.aclose()

            return AdmittedStream(
                stream(), release, media_type="text/event-stream", headers=response_headers,
                delivery_timeout=timeout_seconds + 5,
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
        result = "".join(deltas)
        body = {"request_id": request_id, "model": generation.model, "result": result}
        if standard:
            body = {"id": completion_id, "object": "chat.completion", "created": created,
                    "model": generation.model, "choices": [{"index": 0,
                    "message": {"role": "assistant", "content": result},
                    "finish_reason": generation._finish_reason}], "usage": generation._usage}
        return JSONResponse(body, headers=response_headers)

    return app
