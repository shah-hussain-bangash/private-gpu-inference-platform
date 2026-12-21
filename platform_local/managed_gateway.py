"""Serve one active model revision and control releases against isolated candidates."""

import asyncio
import hashlib
import json
import logging
import os
import sqlite3
from collections.abc import Callable
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from time import time
from typing import Annotated, Literal
from urllib.parse import urlsplit

import httpx
from fastapi import Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from platform_local.alert_delivery import AlertOutbox
from platform_local.browser_sso import BrowserSSO, BrowserSSOSettings
from platform_local.canary import CanaryPolicy, canary_bucket
from platform_local.catalog_signature import verify_catalog
from platform_local.dashboard_controls import mount_dashboard_controls
from platform_local.gateway import Revision, create_app
from platform_local.incidents import IncidentStore, OperationsMonitor
from platform_local.operations_api import mount_operations
from platform_local.operations_store import OperationsStore
from platform_local.platform_auth import IdentityUnavailable, IntrospectionIdentity, LocalIdentity, RoleChecker
from platform_local.release_store import ReleaseConflict, ReleaseStore
from platform_local.release_evidence import EvaluationBinding, PROMPT_VARIANT, VALIDATION_MODEL, ReleaseEvidenceChanged
from platform_local.evidence_fence import EvidenceFenceRef, LocalEvidenceFence
from platform_local.process_approval import ProcessApproval, ProcessApprovalError
from platform_local.frozen_admission import FrozenAdmission, FrozenAdmissionError, FrozenRequirement
from platform_local.shared_state import PostgresReleaseStore, SharedStateUnavailable
from platform_local.vllm_backend import VllmBackend, validated_origin
from platform_local.worker_manifest import WorkerManifestRef
from platform_local.workloads import SharedWorkloadLimiter, WorkloadLimiter, WorkloadPolicy
from platform_local.task_contract import CONTRACT_DIGEST, CONTRACT_VERSION
from rehearsal.evaluate import DATASETS, evaluate, load_dataset, parse_threshold
from rehearsal.release_gate import assess


LOG = logging.getLogger(__name__)


Name = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]
Digest = Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
Minimum = Annotated[str, Field(pattern=r"^(?:0\.[0-9]{1,4}|1(?:\.0{1,4})?)$")]


def fingerprint(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class ServingRevision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    origin: str
    served_model: Annotated[str, Field(min_length=1, max_length=200)]
    model_digest: Digest
    runtime_digest: Digest
    upstream_token_env: Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{0,63}$")] | None = None

    @model_validator(mode="after")
    def check_origin(self):
        self.origin = validated_origin(self.origin)
        if not self.served_model.strip():
            raise ValueError("A served model name is required.")
        return self


class PlatformConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_model: Name = "local-test"
    context_window_tokens: int | None = Field(default=None, ge=1, le=1048576)
    separate_operator_roles: bool = False
    independent_promotion: bool = False
    initial_revision: Name
    revisions: list[ServingRevision] = Field(min_length=2, max_length=16)
    code_revision: Annotated[str, Field(pattern=r"^[0-9a-f]{40}$")]
    dataset: Literal["bilingual-v1", "bilingual-holdout-v1"] = "bilingual-holdout-v1"
    minimum_en: Minimum
    minimum_ar: Minimum
    category_minima: dict[Literal["extraction", "citation", "abstention"], Minimum] = Field(default_factory=dict)
    max_output_tokens: int = Field(default=64, ge=1, le=128)
    max_concurrent: int = Field(default=2, ge=1, le=64)
    request_timeout_seconds: float = Field(default=20, gt=0, le=120)
    validation_timeout_seconds: float = Field(default=180, gt=0, le=900)
    approval_ttl_seconds: int = Field(default=1800, ge=10, le=86400)
    enable_synthetic_benchmarks: bool = False
    metrics_reader_only: bool = False
    workloads: list[WorkloadPolicy] = Field(default_factory=list, max_length=128)
    slo_success_percent: float = Field(default=99.0, gt=0, le=100)
    slo_p95_ms: int = Field(default=2000, ge=1, le=120000)
    monitoring_interval_seconds: float = Field(default=20, ge=2, le=300)
    canary: CanaryPolicy = Field(default_factory=CanaryPolicy)
    release_quality_mode: Literal['legacy-rehearsal','frozen-workstation-v1'] = 'legacy-rehearsal'
    frozen_quality: dict[Name,FrozenRequirement] = Field(default_factory=dict,max_length=16)
    worker_identity: dict[Name, Digest] = Field(default_factory=dict, max_length=16)
    worker_manifests: dict[Name, WorkerManifestRef] = Field(default_factory=dict, max_length=16)
    evidence_fence: EvidenceFenceRef | None = None
    approval_scope: Literal["persistent-evidence", "gateway-process"] = "persistent-evidence"

    @model_validator(mode="after")
    def check_catalog(self):
        origins = [item.origin for item in self.revisions]
        names = {item.name for item in self.revisions}
        if len(set(origins)) != len(origins) or len(names) != len(origins) or self.initial_revision not in names:
            raise ValueError("Use unique revision names and origins and an initial revision in the catalog.")
        if min(parse_threshold(self.minimum_en), parse_threshold(self.minimum_ar)) <= 0:
            raise ValueError("Set positive minimum accuracy for both languages.")
        if any(parse_threshold(value) <= 0 for value in self.category_minima.values()):
            raise ValueError("Set positive minimum accuracy for each configured task.")
        WorkloadLimiter(self.workloads)
        if set(self.worker_manifests) - set(self.worker_identity):
            raise ValueError("Every worker manifest requires a configured identity pin.")
        if set(self.worker_identity) - names:
            raise ValueError("Worker identity pins must name configured serving revisions.")
        if set(self.frozen_quality)-names:
            raise ValueError('Frozen evidence requirements must name configured serving revisions.')
        if self.frozen_quality and self.release_quality_mode!='frozen-workstation-v1':
            raise ValueError('Frozen evidence cannot be configured in legacy rehearsal mode.')
        if any(row.max_inflight > self.max_concurrent for row in self.workloads):
            raise ValueError("Workload concurrency cannot exceed the gateway capacity.")
        return self


class CandidateSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision: Name


class CanarySelection(CandidateSelection):
    percent: int = Field(ge=1, le=50)


def identity_from_env() -> RoleChecker:
    mode = os.environ.get("PLATFORM_AUTH_MODE")
    if mode == "local":
        return LocalIdentity(os.environ["LOCAL_GATEWAY_TOKEN"], os.environ["LOCAL_RELEASE_TOKEN"])
    if mode != "introspection":
        raise ValueError("Set PLATFORM_AUTH_MODE to local or introspection.")
    endpoint = os.environ["PLATFORM_INTROSPECTION_URL"]
    url = urlsplit(endpoint)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("Use a trusted HTTPS introspection endpoint without credentials, query or fragment.")
    scopes = {"inference": os.environ["PLATFORM_APP_SCOPE"], "release": os.environ["PLATFORM_RELEASE_SCOPE"]}
    for role, variable in (("operations", "PLATFORM_OPERATIONS_SCOPE"),
                           ("validate", "PLATFORM_VALIDATE_SCOPE"), ("promote", "PLATFORM_PROMOTE_SCOPE")):
        if value := os.environ.get(variable):
            scopes[role] = value
    if metrics_scope := os.environ.get("PLATFORM_METRICS_SCOPE"):
        scopes["metrics"] = metrics_scope
    if len(set(scopes.values())) != len(scopes) or any(not scope or len(scope.split()) != 1 or scope != scope.strip()
                                           for scope in scopes.values()):
        raise ValueError("Set one distinct application scope and one distinct operator scope.")
    settings = {
        "issuer": os.environ["PLATFORM_TOKEN_ISSUER"],
        "audience": os.environ["PLATFORM_TOKEN_AUDIENCE"],
        "client_id": os.environ["PLATFORM_INTROSPECTION_CLIENT_ID"],
        "client_secret": os.environ["PLATFORM_INTROSPECTION_CLIENT_SECRET"],
    }
    if not all(settings.values()):
        raise ValueError("Introspection issuer, audience and client credentials are required.")
    return IntrospectionIdentity(endpoint=endpoint, scopes=scopes, **settings)


def serving_backend(spec: ServingRevision) -> VllmBackend:
    token = os.environ[spec.upstream_token_env] if spec.upstream_token_env else None
    if spec.upstream_token_env and not token:
        raise ValueError(f"Missing upstream token for {spec.name}.")
    return VllmBackend(spec.origin, spec.served_model, token,
                       ca_bundle=os.environ.get("PLATFORM_UPSTREAM_CA_BUNDLE"))


def build_managed_gateway(
    config: PlatformConfig,
    state_path: Path,
    identity: RoleChecker,
    *,
    backend_factory: Callable[[ServingRevision], VllmBackend] = serving_backend,
    demo_workspace: bool = False,
    shared_dsn: str | None = None,
    browser_sso: BrowserSSOSettings | None = None,
    document_review_cases: list[dict] | None = None,
):
    config = config.model_copy(deep=True)  # Serving/checks must use the same captured caller configuration.
    process_approval = ProcessApproval(config.approval_scope == "gateway-process")
    if process_approval.enabled and shared_dsn:
        raise ValueError("Gateway-process approval supports local SQLite, not shared state.")
    fence = None
    if config.evidence_fence is not None:
        if shared_dsn:
            raise ValueError("Local evidence fencing supports only one SQLite release store, not shared state.")
        fence = LocalEvidenceFence(config.evidence_fence.path, state_path)
    if config.separate_operator_roles:
        if isinstance(identity, LocalIdentity):
            raise ValueError("Separate operator roles require organization-issued scoped identities.")
        if isinstance(identity, IntrospectionIdentity) and not {"operations", "validate", "promote"} <= identity.scopes.keys():
            raise ValueError("Configure operations, validation and promotion scopes before enabling separate roles.")
    dataset_path = DATASETS[config.dataset] if config.release_quality_mode=='legacy-rehearsal' else None
    if dataset_path is not None:
        dataset, dataset_digest, _ = load_dataset(dataset_path)
        evaluation_binding = EvaluationBinding(dataset_path,dataset_digest)
    else:
        dataset=dataset_digest=evaluation_binding=None
    frozen_admission = FrozenAdmission(config.frozen_quality) if config.release_quality_mode=='frozen-workstation-v1' else None
    minima = {"en": parse_threshold(config.minimum_en), "ar": parse_threshold(config.minimum_ar)}
    policy_inputs = {
        "code": config.code_revision, "dataset": dataset_digest,
        "evidence_check_protocol": "durable-primary-intent-v1",
        "minimum_en": config.minimum_en, "minimum_ar": config.minimum_ar,
        "max_output_tokens": config.max_output_tokens, "request_timeout": float(config.request_timeout_seconds),
        "public_model": config.public_model, "context_window_tokens": config.context_window_tokens,
        "independent_promotion": config.independent_promotion,
        "evaluation_binding": evaluation_binding.pinned if evaluation_binding else None,
    }
    if frozen_admission is not None:policy_inputs['frozen_admission']=frozen_admission.policy_binding()
    if config.canary.max_percent:
        policy_inputs["canary"] = {**config.canary.model_dump(), "success_percent": float(config.canary.success_percent)}
    category_minima = dict(config.category_minima)
    if category_minima:
        policy_inputs["category_minima"] = category_minima
    if any(row.allowed_tasks or row.require_task_contract for row in config.workloads):
        policy_inputs['task_contract'] = dict(version=CONTRACT_VERSION,sha256=CONTRACT_DIGEST,
            workloads=[dict(name=row.name,allowed_tasks=sorted(row.allowed_tasks),required=row.require_task_contract)
                       for row in sorted(config.workloads,key=lambda item:item.name)])
    if config.worker_identity:
        policy_inputs["worker_identity"] = dict(config.worker_identity)
    manifests = {}
    for spec in config.revisions:
        if spec.name in config.worker_manifests:
            manifest = config.worker_manifests[spec.name].load(config.worker_identity[spec.name])
            manifest.check_catalog(spec, context_window_tokens=config.context_window_tokens,
                                   max_output_tokens=config.max_output_tokens)
            manifests[spec.name] = manifest
    if manifests:
        policy_inputs["worker_manifests"] = {name: manifest.identity() for name, manifest in manifests.items()}
    if fence is not None:
        policy_inputs["evidence_fence"] = fence.policy_binding()
    if process_approval.enabled:
        policy_inputs["approval_scope"] = "gateway-process-v1"
    policy = fingerprint(policy_inputs)
    fingerprints = {
        spec.name: fingerprint(spec.model_dump(exclude={"upstream_token_env"})) for spec in config.revisions
    }
    revisions = {spec.name: Revision(spec.name, backend_factory(spec)) for spec in config.revisions}
    for name, expected in config.worker_identity.items():
        backend = revisions[name].backend
        if type(backend) is not VllmBackend:
            raise ValueError("Worker identity enforcement requires the vLLM HTTP backend.")
        if sum(item.backend is backend for item in revisions.values()) != 1:
            raise ValueError("A pinned worker backend cannot be shared between revisions.")
        backend.expected_worker_identity = expected
        if name in manifests:
            backend.generation_profile = manifests[name].generation
    store = (PostgresReleaseStore(shared_dsn, config.initial_revision, fingerprints) if shared_dsn
             else ReleaseStore(state_path, config.initial_revision, fingerprints))
    if browser_sso and demo_workspace:
        raise ValueError("Browser organization sign-in is available only on the managed gateway.")
    browser_identity = BrowserSSO(store, identity, browser_sso) if browser_sso else None
    operations = OperationsStore(store)
    alerts = AlertOutbox.from_env(store) if not demo_workspace else None
    incidents = IncidentStore(operations, alerts)
    validation_lock = asyncio.Lock()
    evidence_hold_generation = -1  # Failed audit persistence must not revive an observed stale generation locally.
    workloads = None
    if config.workloads:
        workloads = (SharedWorkloadLimiter(config.workloads, store, config.request_timeout_seconds) if shared_dsn
                     else WorkloadLimiter(config.workloads))
        workloads.attach_store(store)

    async def actor(request: Request, role: str) -> str | None:
        try:
            return await asyncio.wait_for(identity(request, role), timeout=5)
        except TimeoutError as error:
            raise IdentityUnavailable from error

    async def authenticate(request: Request) -> bool:
        subject = await actor(request, "inference")
        request.state.workload_subject = subject
        return subject is not None

    async def operator(request: Request) -> str:
        subject = await actor(request, "release")
        if subject is None:
            raise HTTPException(401, "operator_required")
        return subject

    async def reader(request: Request) -> str:
        if not config.separate_operator_roles:
            return await operator(request)
        subject = await actor(request, "operations")
        if subject is None:
            raise HTTPException(403, "operations_reader_required")
        return subject

    async def release_actor(request: Request, action: str) -> str:
        if not config.separate_operator_roles:
            return await operator(request)
        subject = await actor(request, "validate" if action == "validate" else "promote")
        if subject is None:
            raise HTTPException(403, "release_permission_required")
        return subject

    async def metrics_reader(request: Request) -> str:
        if not config.metrics_reader_only:
            return await operator(request)
        subject = await actor(request, "metrics")
        if subject is None:
            raise HTTPException(401, "metrics_reader_required")
        return subject

    async def permissions(request: Request) -> dict:
        if not config.separate_operator_roles:
            operator_access = await actor(request, "release") is not None
            return {"read": operator_access, "operate": operator_access,
                    "validate": operator_access, "promote": operator_access}
        roles = ("operations", "release", "validate", "promote")
        subjects = await asyncio.gather(*(actor(request, role) for role in roles))
        return dict(zip(("read", "operate", "validate", "promote"), (subject is not None for subject in subjects)))

    async def route_request(request_id: str) -> tuple[Revision, int | None]:
        state = await asyncio.to_thread(store.status)
        canary = state["canary"]
        if canary and not await evidence_current(state,canary['revision'],routing=True):
            return revisions[state['active']], None
        if (
            canary and canary["policy"] == policy and canary["expires_at"] > time()
            and canary["revision"] in revisions and canary_bucket(request_id) < canary["percent"]
        ):
            return revisions[canary["revision"]], canary["generation"]
        return revisions[state["active"]], None

    async def healthy(name: str, timeout: float | None = None) -> bool:
        try:
            result = await asyncio.wait_for(revisions[name].backend.ready(),
                                            timeout=timeout or config.request_timeout_seconds)
            if type(result) is not bool:
                LOG.warning("Serving readiness probe returned a non-boolean result")
                return False
            return result
        except (httpx.HTTPError, TimeoutError):
            return False
        except Exception as error:
            LOG.warning("Serving readiness probe failed (%s)", type(error).__name__)
            return False

    async def ready() -> bool:
        state = await asyncio.to_thread(store.status)
        return await healthy(state["active"])

    async def guard_canary() -> None:
        while True:
            try:
                snapshot = await asyncio.to_thread(store.canary_status, config.canary)
                canary = snapshot["release"]["canary"]
                reason = None
                if canary:
                    if not await evidence_current(snapshot['release'],canary['revision'],routing=True):
                        pass  # Keep the normal guard polling delay after revocation or persistence failure.
                    elif canary["expires_at"] <= time():
                        reason = "window_expired"
                    elif snapshot["evidence"]["degraded"]:
                        reason = "quality_gate_failed"
                    elif not await healthy(canary["revision"], timeout=min(3, config.request_timeout_seconds)):
                        reason = "candidate_unready"
                if reason:
                    await asyncio.to_thread(store.stop_canary, snapshot["release"]["generation"],
                                            actor="system:canary-guard", reason=reason, limits=config.canary)
            except ReleaseConflict:
                pass  # A replica or operator already changed the rollout.
            except (sqlite3.Error, SharedStateUnavailable):
                LOG.warning("Canary guard state temporarily unavailable")
            await asyncio.sleep(min(5, config.monitoring_interval_seconds))

    async def record_observation(observation):
        await asyncio.to_thread(operations.observe, observation)

    app = create_app(
        token="", release_token="", readiness_check=ready, authenticate=authenticate,
        route_request=route_request, max_concurrent=config.max_concurrent,
        timeout_seconds=config.request_timeout_seconds, observe=record_observation, workloads=workloads,
        public_model=config.public_model,
        context_limits={config.public_model: config.context_window_tokens} if config.context_window_tokens else {},
        output_limits={config.public_model: config.max_output_tokens},
    )
    monitor = OperationsMonitor(
        operations, incidents, lambda revision: revisions[revision].backend.ready(),
        target_success=config.slo_success_percent, target_p95_ms=config.slo_p95_ms,
        interval_seconds=config.monitoring_interval_seconds,
    )

    @asynccontextmanager
    async def monitor_lifespan(_app):
        tasks = [asyncio.create_task(monitor.run())]
        if alerts:
            tasks.append(asyncio.create_task(alerts.run()))
        if config.canary.max_percent:
            tasks.append(asyncio.create_task(guard_canary()))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                with suppress(asyncio.CancelledError):
                    await task

    app.router.lifespan_context = monitor_lifespan
    app.state.release_store = store
    app.state.serving_backends = [item.backend for item in revisions.values()]
    mount_operations(
        app, storage=operations, incidents=incidents, revisions=revisions, require_operator=operator,
        work_lock=validation_lock, allow_benchmarks=config.enable_synthetic_benchmarks,
        max_concurrent=config.max_concurrent, request_timeout=config.request_timeout_seconds,
        target_success=config.slo_success_percent, target_p95_ms=config.slo_p95_ms, demo=demo_workspace,
        code_revision=config.code_revision, workloads=workloads, alerts=alerts, require_metrics=metrics_reader,
        canary_limits=config.canary, browser_sso=browser_identity is not None, require_reader=reader,
        permission_resolver=permissions,
        approval_snapshot=lambda state: process_approval.summary(state['approval'], state['canary']),
    )

    mount_dashboard_controls(app, store=store, config=config, workloads=workloads, require_reader=reader,
                             require_operator=operator, permissions=permissions, demo=demo_workspace,
                             review_cases=document_review_cases)
    if browser_identity:
        browser_identity.mount(app)

    @app.exception_handler(ProcessApprovalError)
    async def process_owner_error(_request, error):
        return JSONResponse({"error": {"category": str(error)}}, status_code=503)

    @app.exception_handler(ReleaseConflict)
    async def conflict(_request, error):
        return JSONResponse({"error": {"category": str(error)}}, status_code=409)

    @app.exception_handler(sqlite3.Error)
    @app.exception_handler(SharedStateUnavailable)
    @app.exception_handler(IdentityUnavailable)
    async def dependency_unavailable(_request, error):
        category = "identity_unavailable" if isinstance(error, IdentityUnavailable) else "release_store_unavailable"
        return JSONResponse({"error": {"category": category}}, status_code=503)

    @app.get("/internal/releases")
    async def status(request: Request):
        await reader(request)
        state = await asyncio.to_thread(store.status)
        ownership = {}
        if process_approval.enabled:
            assessment = process_approval.summary(state['approval'], state['canary'])
            ownership = dict(approval_scope=assessment['scope'], approval_owner_matches=assessment['owner_matches'],
                             candidate_routing_paused_by_owner=assessment['candidate_routing_paused_by_owner'])
        pending = isinstance(state["approval"], dict) and "evidence_check_pending" in state["approval"]
        checkpoint = (dict(candidate_evidence_check_pending=True,
                           candidate_routing_paused_by_evidence_check=bool(state["canary"])) if pending else {})
        return {
            **state, **ownership, **checkpoint,
            "configured_revisions": sorted(revisions),
            "policy": policy,
            "release_quality_mode": config.release_quality_mode,
            "canary_max_percent": config.canary.max_percent,
        }

    @app.get("/internal/releases/history")
    async def history(
        request: Request, after: Annotated[int, Query(ge=0, lt=2**63)] = 0,
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
    ):
        await reader(request)
        return {"events": await asyncio.to_thread(store.history, after, limit)}

    @app.get("/internal/releases/quality")
    async def release_quality(request: Request):
        await reader(request)
        events = await asyncio.to_thread(store.recent_history, 30, action="validate")
        return {"events": events}

    async def validate(name: str) -> dict:
        if frozen_admission is not None:
            try:
                evidence=await asyncio.to_thread(frozen_admission.admit,name,fingerprints[name])
                return dict(passed=True,frozen_evidence=evidence,validation_mode='frozen-workstation-v1')
            except FrozenAdmissionError as error:
                return dict(passed=False,reason=error.code,validation_mode='frozen-workstation-v1')
        await asyncio.to_thread(evaluation_binding.assert_current)
        backend = revisions[name].backend
        gate_token = "internal-asgi-transport"
        candidate = create_app(
            token=gate_token, backend=backend, release_token="",
            timeout_seconds=config.request_timeout_seconds, max_concurrent=1,
        )
        async with asyncio.timeout(config.validation_timeout_seconds):
            async with httpx.AsyncClient(
                base_url="http://validation.local", transport=httpx.ASGITransport(app=candidate),
                headers={"Authorization": f"Bearer {gate_token}"},
            ) as client:
                report = await evaluate(
                    client, label=f"release-{name}", revision=config.code_revision,
                    environment="operator-approved-endpoint", max_output_tokens=config.max_output_tokens,
                    dataset_path=dataset_path, prompt_variant=PROMPT_VARIANT, model=VALIDATION_MODEL,
                )
        if report["dataset_sha256"] != dataset_digest:
            raise RuntimeError("Frozen evaluation dataset changed while the gateway was running.")
        captured = await asyncio.to_thread(evaluation_binding.capture,report,fingerprints[name])
        decision = assess(
            report, dataset_path=dataset_path, revision=config.code_revision,
            environment="operator-approved-endpoint", max_output_tokens=config.max_output_tokens,
            minima=minima, category_minima=category_minima,
        )
        return {"passed": decision["decision"] == "allow", "scores": report["by_language"],
                "quality_evidence": captured,
                "scores_by_category": decision["by_category"], "failed_cases": [
            row["id"] for row in report["cases"] if not row["exact_match"]
        ]}

    def replay_approval(state,name):
        process_approval.assert_approval(state["approval"])
        if fence is not None:
            fence.assert_allowed(state["generation"])
        if state['generation']<=evidence_hold_generation:
            raise ReleaseEvidenceChanged('This process observed an unconfirmed stale generation.')
        approval=state['approval']
        if (not approval or approval.get('policy')!=policy or approval.get('revision')!=name
                or approval.get('fingerprint')!=fingerprints[name]):
            raise ReleaseEvidenceChanged('Approval no longer matches release policy.')
        if frozen_admission is not None:
            frozen_admission.replay(approval,name,fingerprints[name])
            return
        report=evaluation_binding.report(approval,fingerprints[name])
        result=assess(report,dataset_path=dataset_path,revision=config.code_revision,
            environment='operator-approved-endpoint',max_output_tokens=config.max_output_tokens,
            minima=minima,category_minima=category_minima)
        if result['decision']!='allow':raise ReleaseEvidenceChanged('Retained evaluation does not pass.')

    async def evidence_current(state,name,*,routing=False,reserve=False):
        nonlocal evidence_hold_generation
        if not state['approval'] and not state['canary']:
            if frozen_admission is not None:
                raise ReleaseConflict('candidate_requires_frozen_validation')
            if process_approval.enabled:
                raise ReleaseConflict('candidate_requires_current_gateway_validation')
            if reserve:
                raise ReleaseConflict("candidate_requires_validation")
            return True  # The store still refuses promotion without approval.
        ticket = None
        if state["generation"] > evidence_hold_generation:
            try:
                ticket = await asyncio.to_thread(store.begin_evidence_check, state["generation"])
            except (sqlite3.Error, SharedStateUnavailable, ReleaseConflict):
                LOG.warning("Evidence replay intent unavailable; candidate held")
                if not routing:
                    raise
                return False
            if ticket is None:
                if not routing:
                    raise ReleaseConflict("candidate_evidence_check_pending")
                return False
        try:
            await asyncio.to_thread(replay_approval,state,name)
        except (ValueError,KeyError,TypeError,OSError,AttributeError,sqlite3.Error):
            evidence_hold_generation=max(evidence_hold_generation,state['generation'])
            if fence is not None:
                try:
                    await asyncio.to_thread(fence.block,state['generation'])
                except (OSError,ValueError,sqlite3.Error) as error:
                    LOG.warning('Independent evidence fence could not be persisted (%s)',type(error).__name__)
            try:
                await asyncio.to_thread(store.invalidate_evidence,state['generation'],actor='system:release-evidence')
            except Exception as error:
                LOG.warning('Release evidence revocation could not be persisted (%s)',type(error).__name__)
                if not routing:raise
            if not routing:raise ReleaseConflict('release_evidence_changed') from None
            return False  # The committed intent survives both failed revocation writes.
        if reserve:
            return ticket  # Consumed with the state change and its audit in one transaction.
        try:
            await asyncio.to_thread(store.finish_evidence_check, state["generation"], ticket)
        except (sqlite3.Error, SharedStateUnavailable, ReleaseConflict):
            LOG.warning("Evidence replay completion unavailable; candidate held")
            if not routing:
                raise
            return False
        return True

    async def checked_transition(method, generation, ticket, **kwargs):
        try:
            return await asyncio.to_thread(method, generation, evidence_ticket=ticket, **kwargs)
        except ReleaseConflict:
            # A confirmed gate rejection must not strand an otherwise valid canary.
            # Persistence/commit errors and cancellation deliberately retain the hold.
            if ticket is not None:
                try:
                    await asyncio.to_thread(store.finish_evidence_check, generation, ticket)
                except (sqlite3.Error, SharedStateUnavailable, ReleaseConflict):
                    LOG.warning("Rejected release check remains held; completion unavailable")
            raise

    def validation_detail(name, subject, result):
        detail = {
            **result, "validated_by": subject, "revision": name, "policy": policy, "fingerprint": fingerprints[name],
            "checked_at": int(time()), "dataset": dataset, "dataset_sha256": dataset_digest,
            "minimum_by_language": {lang: str(minimum) for lang, minimum in minima.items()},
        }
        if frozen_admission is not None:
            for key in ('dataset','dataset_sha256','minimum_by_language'):detail.pop(key,None)
            detail['validation_mode']='frozen-workstation-v1'
        return process_approval.stamp(detail)

    async def release_body(request: Request, model: type[CandidateSelection]) -> CandidateSelection:
        raw = bytearray()
        try:
            async with asyncio.timeout(config.request_timeout_seconds):
                async for chunk in request.stream():
                    if len(raw) + len(chunk) > 1024:
                        raise HTTPException(413, "release_body_too_large")
                    raw.extend(chunk)
            return model.model_validate_json(raw)
        except ValidationError as error:
            raise HTTPException(400, "invalid_release_request") from error
        except TimeoutError as error:
            raise HTTPException(408, "release_body_timeout") from error

    @app.post("/internal/releases/canary")
    async def set_canary(request: Request, generation: Annotated[int, Header(alias="X-Release-Generation", ge=0, lt=2**63)]):
        subject = await release_actor(request, "promote")
        selection = await release_body(request, CanarySelection)
        if not config.canary.max_percent:
            raise HTTPException(409, "canary_disabled")
        if selection.revision not in revisions:
            raise HTTPException(404, "unknown_revision")
        state = await asyncio.to_thread(store.status)
        store.expect_generation(state,generation)
        await evidence_current(state,selection.revision)
        if config.independent_promotion:
            state = await asyncio.to_thread(store.status)
            approval = state.get("approval") or {}
            if not approval.get("validated_by") or approval["validated_by"] == subject:
                raise HTTPException(403, "independent_promoter_required")
        if not await healthy(selection.revision):
            raise HTTPException(503, "target_unready")
        ticket = await evidence_current(state,selection.revision,reserve=True)
        return await checked_transition(
            store.set_canary, generation, ticket, actor=subject, revision=selection.revision,
            percent=selection.percent, policy=policy, ttl=config.approval_ttl_seconds, limits=config.canary,
        )

    @app.delete("/internal/releases/canary")
    async def stop_canary(request: Request, generation: Annotated[int, Header(alias="X-Release-Generation", ge=0, lt=2**63)]):
        subject = await release_actor(request, "promote")
        return await asyncio.to_thread(store.stop_canary, generation, actor=subject,
                                       reason="operator_stopped", limits=config.canary)

    @app.post("/internal/releases/{action}")
    async def release(
        action: Literal["validate", "promote", "rollback"], request: Request,
        generation: Annotated[int, Header(alias="X-Release-Generation", ge=0, lt=2**63)],
    ):
        subject = await release_actor(request, action)
        name = (await release_body(request, CandidateSelection)).revision
        if name not in revisions:
            raise HTTPException(404, "unknown_revision")
        state = await asyncio.to_thread(store.status)
        store.expect_generation(state, generation)
        if name == state["active"]:
            raise ReleaseConflict("revision_already_active")
        if validation_lock.locked():
            raise HTTPException(429, "validation_in_progress", headers={"Retry-After": "1"})
        async with validation_lock:
            if action == "validate":
                process_approval.assert_process()
                if state["canary"]:
                    raise ReleaseConflict("stop_canary_before_validation")
                prepared = await asyncio.to_thread(store.begin_validation, generation, actor=subject, revision=name)
                generation = prepared["generation"]
                try:
                    result = await validate(name)
                except asyncio.CancelledError:
                    detail = validation_detail(name, subject, {"passed": False, "reason": "validation_cancelled"})
                    # Retain/await the write even if cancellation is requested again.
                    # The existing store timeouts bound ordinary lock/connect waits.
                    write = asyncio.create_task(asyncio.to_thread(
                        store.record_validation, generation, actor=subject, detail=detail))
                    try:
                        while not write.done():
                            with suppress(asyncio.CancelledError):
                                await asyncio.shield(write)
                        write.result()
                    except ReleaseConflict:
                        LOG.info("Cancelled validation superseded by a newer release generation")
                    except Exception as error:
                        LOG.warning("Cancelled validation could not be recorded: %s", type(error).__name__)
                    raise
                except TimeoutError:
                    result = {"passed": False, "reason": "validation_timeout"}
                except Exception as error:
                    # A failed revalidation must replace any earlier approval.
                    # Preserve the audit category without exposing input/endpoint details.
                    LOG.warning("Release validation failed: %s", type(error).__name__)
                    result = {"passed": False, "reason": "validation_error", "error_type": type(error).__name__}
                detail = validation_detail(name, subject, result)
                current = await asyncio.to_thread(store.record_validation, generation, actor=subject, detail=detail)
                return JSONResponse({"state": current, "validation": detail}, status_code=200 if detail["passed"] else 422)
            if action == "promote" and config.independent_promotion:
                approval = state.get("approval") or {}
                if not approval.get("validated_by") or approval["validated_by"] == subject:
                    raise HTTPException(403, "independent_promoter_required")
            if action == 'promote':await evidence_current(state,name)
            if not await healthy(name):
                raise HTTPException(503, "target_unready")
            ticket = await evidence_current(state,name,reserve=True) if action == 'promote' else None
            return await checked_transition(
                store.switch, generation, ticket, action=action, actor=subject, revision=name, policy=policy,
                ttl=config.approval_ttl_seconds, limits=config.canary,
            )

    return app


def create_managed_app():
    raw_config = Path(os.environ["PLATFORM_CONFIG"]).read_bytes()
    trust_anchor = os.environ.get("PLATFORM_CATALOG_PUBLIC_KEY")
    signature = os.environ.get("PLATFORM_CATALOG_SIGNATURE")
    if trust_anchor or signature or os.environ.get("PLATFORM_REQUIRE_SIGNED_CATALOG") == "1":
        if not trust_anchor or not signature:
            raise ValueError("Set the catalog trust anchor and signature.")
        verify_catalog(raw_config, Path(trust_anchor), signature)
    config = PlatformConfig.model_validate_json(raw_config)
    if os.environ.get('PLATFORM_REQUIRE_FROZEN_ADMISSION')=='1' and config.release_quality_mode!='frozen-workstation-v1':
        raise ValueError('Frozen workstation admission is required by this deployment.')
    shared_dsn = os.environ.get("PLATFORM_POSTGRES_DSN")
    if os.environ.get("PLATFORM_REQUIRE_SHARED_STATE") == "1" and not shared_dsn:
        raise ValueError("Shared-state deployment requires PLATFORM_POSTGRES_DSN.")
    if config.metrics_reader_only and (
        os.environ.get("PLATFORM_AUTH_MODE") != "introspection" or not os.environ.get("PLATFORM_METRICS_SCOPE")
    ):
        raise ValueError("Dedicated metrics access requires introspection and PLATFORM_METRICS_SCOPE.")
    app = build_managed_gateway(
        config, Path(os.environ.get("PLATFORM_STATE_DB", "/var/lib/private-inference/releases.sqlite3")),
        identity_from_env(), shared_dsn=shared_dsn, browser_sso=BrowserSSOSettings.from_env(),
    )
    if endpoint := os.environ.get("PLATFORM_OTLP_TRACES_ENDPOINT"):
        from platform_local.telemetry_traces import instrument_gateway

        instrument_gateway(app, endpoint)
    return app
