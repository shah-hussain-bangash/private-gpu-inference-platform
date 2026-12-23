"""Authenticated operations console, telemetry and synthetic benchmark controls."""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from time import time
from typing import Annotated, Literal
from uuid import uuid4

import httpx
from fastapi import FastAPI, Header, HTTPException, Path as RoutePath, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from platform_local.alert_delivery import AlertOutbox
from platform_local.benchmark import FIXTURES, run
from platform_local.canary import CanaryPolicy
from platform_local.development_plan import development_plan
from platform_local.gateway import Revision, create_app as inference_app
from platform_local.gpu_fleet import GpuFleet
from platform_local.incidents import IncidentStore
from platform_local.metrics_export import encode_overview
from platform_local.operations_store import OperationsStore, timestamp
from platform_local.production_evidence import (
    TRACKS, ChecklistUpdate, Deployment, EvidenceHash, GitSHA, ProductionReview, ReviewChanged, ReviewStore, launch_review, staging_checklist,
)
from platform_local.shared_state import PostgresReleaseStore
from platform_local.staging_reports import REPORT_TYPES, ReportIntake, compile_reports
from platform_local.workloads import SharedWorkloadLimiter, WorkloadLimiter
from rehearsal.evaluate import DATASETS, load_dataset


ASSETS = Path(__file__).with_name("operations_ui")
WORKSTATION_ARCHIVE = ASSETS.parents[1] / "evidence" / "rtx3080-workstation-2026-12-04.json"
DEMO_USERNAME = "demo"
DEMO_PASSWORD = "gpu-demo"


class DemoSignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


def mount_operations(
    app: FastAPI, *, storage: OperationsStore, incidents: IncidentStore, revisions: dict[str, Revision],
    require_operator: Callable[[Request], Awaitable[str]], work_lock: asyncio.Lock,
    allow_benchmarks: bool, max_concurrent: int, request_timeout: float,
    target_success: float, target_p95_ms: int, demo: bool, code_revision: str,
    workloads: WorkloadLimiter | None, alerts: AlertOutbox | None,
    require_metrics: Callable[[Request], Awaitable[str]], canary_limits: CanaryPolicy, browser_sso: bool = False,
    require_reader: Callable[[Request], Awaitable[str]] | None = None,
    permission_resolver=None, approval_snapshot: Callable[[dict], dict] | None = None,
):
    require_reader = require_reader or require_operator
    reviews = ReviewStore(storage.store)
    fleet = None if demo else GpuFleet.from_env()
    app.mount("/operations/assets", StaticFiles(directory=ASSETS), name="operations-assets")

    @app.get("/operations/")
    async def operations_page():
        return FileResponse(ASSETS / "index.html", headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": (
                "default-src 'self'; connect-src 'self'; form-action 'none'; "
                "frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
            ),
            "X-Content-Type-Options": "nosniff",
        })

    @app.get("/operations/config")
    async def capabilities():
        data = {"demo": demo, "synthetic_benchmarks": allow_benchmarks, "browser_sso": browser_sso}
        if demo:
            data["demo_credentials"] = {"username": DEMO_USERNAME, "password": DEMO_PASSWORD}
        return data

    @app.get("/internal/operations/session")
    async def operator_session(request: Request):
        await require_reader(request)
        session = {"authenticated": True}
        if permission_resolver:
            session["permissions"] = await permission_resolver(request)
        if browser_sso and getattr(request.state, "browser_operator_token", None):
            session["browser_session"] = True
        return JSONResponse(session, headers={"Cache-Control": "no-store"})

    @app.get("/internal/operations/development-plan")
    async def project_development_plan(request: Request):
        await require_reader(request)
        data = await asyncio.to_thread(development_plan)
        return JSONResponse(data, headers={"Cache-Control": "no-store"})

    async def probe_revision(name: str) -> dict:
        try:
            healthy = await asyncio.wait_for(revisions[name].backend.ready(), timeout=3)
        except (httpx.HTTPError, TimeoutError):
            healthy = False
        return {"revision": name, "ready": healthy}

    async def operational_snapshot(minutes: int):
        state, metrics, health = await asyncio.gather(
            asyncio.to_thread(storage.store.canary_status, canary_limits),
            asyncio.to_thread(storage.telemetry, minutes),
            asyncio.gather(*(probe_revision(name) for name in sorted(revisions))),
        )
        complete = not metrics["retention_may_truncate_window"]
        count = metrics["request_count"]
        p95 = metrics["p95_gateway_duration_ms"]
        success = 100 * metrics["completed_count"] / count if complete and count else None
        return {
            "release": state["release"],
            "approval_policy": approval_snapshot(state['release']) if approval_snapshot else None,
            "canary": {key: value for key, value in state.items() if key != "release"},
            "health": health,
            "telemetry": metrics,
            "slo": {
                "success_target_percent": target_success, "p95_target_ms": target_p95_ms,
                "success_target_met": None if success is None else success >= target_success,
                "latency_target_met": p95 <= target_p95_ms if complete and p95 is not None else None,
                "sample_complete": complete,
            },
        }

    @app.get("/internal/operations/overview")
    async def overview(request: Request, minutes: Annotated[int, Query(ge=5, le=1440)] = 60):
        await require_reader(request)
        return await operational_snapshot(minutes)

    @app.get("/internal/operations/workstation-evidence")
    async def workstation_evidence(request: Request):
        await require_reader(request)
        if not WORKSTATION_ARCHIVE.is_file():
            raise HTTPException(404, "The workstation evidence archive is not included in this build.")
        return FileResponse(WORKSTATION_ARCHIVE, media_type="application/json", headers={"Cache-Control": "no-store"})

    async def delivery_summary() -> dict:
        return await asyncio.to_thread(alerts.summary) if alerts else {"enabled": False}

    @app.get("/internal/operations/workloads")
    async def workload_overview(request: Request, minutes: Annotated[int, Query(ge=5, le=1440)] = 60):
        await require_reader(request)
        telemetry = await asyncio.to_thread(storage.telemetry, minutes)
        return {
            "enabled": workloads is not None, "window_minutes": minutes,
            "shared": isinstance(workloads, SharedWorkloadLimiter),
            "workloads": [
                {**row, "observed_requests": telemetry["by_workload"].get(row["name"], 0)}
                for row in (await asyncio.to_thread(workloads.summary) if workloads else [])
            ],
            "alert_delivery": await delivery_summary(),
        }

    @app.get("/internal/operations/metrics")
    async def scrape_metrics(request: Request):
        await require_metrics(request)
        overview, delivery = await asyncio.gather(operational_snapshot(5), delivery_summary())
        return Response(
            encode_overview(overview, await asyncio.to_thread(workloads.summary) if workloads else [], delivery)
            + await asyncio.to_thread(storage.cumulative_metrics),
            headers={"Content-Type": "text/plain; version=0.0.4; charset=utf-8", "Cache-Control": "no-store"},
        )

    @app.get("/internal/operations/handover")
    async def handover(request: Request, minutes: Annotated[int, Query(ge=5, le=1440)] = 60):
        await require_reader(request)
        snapshot, alerts, actions, reports, review = await asyncio.gather(
            operational_snapshot(minutes), asyncio.to_thread(incidents.list, 10),
            asyncio.to_thread(storage.store.recent_history, 10),
            asyncio.to_thread(storage.benchmarks, 5), asyncio.to_thread(reviews.latest),
        )
        release = snapshot["release"]
        verified_revision = review is not None and review["report"]["git_revision"] == code_revision
        return JSONResponse({
            "schema_version": 1,
            "captured_at": timestamp(time()),
            "environment": "cpu-fixtures" if demo else "managed-gateway",
            "git_revision": code_revision,
            "release": {key: release[key] for key in ("generation", "active", "previous")},
            "approval_policy": snapshot['approval_policy'],
            "health": snapshot["health"],
            "telemetry": snapshot["telemetry"],
            "slo": snapshot["slo"],
            "incidents": alerts,
            "recent_release_actions": [
                {key: action[key] for key in ("generation", "action", "revision", "event_time")}
                for action in actions
            ],
            "recent_benchmarks": [
                {key: report[key] for key in ("id", "revision", "finished_at", "outcome", "environment")}
                for report in reports
            ],
            "production_review": (
                {"id": review["id"], "tracks": review["tracks"]} if verified_revision else None
            ),
        }, headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="gpu-operations-handover.json"',
        })

    @app.get("/internal/operations/requests")
    async def requests(
        request: Request, minutes: Annotated[int, Query(ge=5, le=1440)] = 60,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
        outcome: Literal["completed", "capacity_exceeded", "release_unavailable",
                         "generation_timeout", "backend_failure", "cancelled", "workload_concurrency_exceeded",
                         "workload_rate_exceeded", "workload_output_limit_exceeded",
                         "workload_admission_unavailable"] | None = None,
        request_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
    ):
        await require_reader(request)
        rows = await asyncio.to_thread(
            storage.recent_requests, minutes=minutes, limit=limit, outcome=outcome, request_id=request_id,
        )
        return {"requests": rows}

    @app.get("/internal/operations/incidents")
    async def list_incidents(request: Request):
        await require_reader(request)
        return await asyncio.to_thread(incidents.list)

    @app.post("/internal/operations/incidents/{incident_id}/acknowledge")
    async def acknowledge(request: Request, incident_id: Annotated[str, RoutePath(pattern=r"^[0-9a-f]{32}$")]):
        actor = await require_operator(request)
        incident = await asyncio.to_thread(incidents.acknowledge, incident_id, actor)
        if incident is None:
            raise HTTPException(404, "incident_not_found")
        if incident["resolved_at"] is not None and incident["acknowledged_at"] is None:
            raise HTTPException(409, "incident_already_resolved")
        return incident

    def launch_status(latest):
        launch = launch_review(latest, code_revision, demo=demo)
        launch["integrations"] = [] if demo else [
            {"title": name, "configured": bool(configured)} for name, configured in (
                ("Organization sign-in", browser_sso),
                ("Shared PostgreSQL", isinstance(storage.store, PostgresReleaseStore)),
                ("GPU fleet collector", fleet),
                ("Incident paging", alerts),
                ("Canary traffic splits", canary_limits.max_percent),
            )
        ]
        return launch

    @app.get("/internal/operations/production-review")
    async def production_review(request: Request):
        await require_reader(request)
        latest = await asyncio.to_thread(reviews.latest)
        return {"tracks": TRACKS, "deployed_git_revision": code_revision, "latest": latest,
                "staging_checklist": staging_checklist(latest, code_revision), "demo": demo,
                "launch": launch_status(latest),
                "report_types": [{"kind": kind, "title": title, "files": files} for kind, title, files in REPORT_TYPES]}

    @app.get("/internal/operations/production-review/handover")
    async def staging_handover(request: Request):
        await require_reader(request)
        latest = await asyncio.to_thread(reviews.latest)
        launch = launch_status(latest)
        return JSONResponse({
            "schema_version": 1, "git_revision": code_revision, "environment": "cpu-demo" if demo else "gateway",
            "launch": launch, "staging_checklist": staging_checklist(latest, code_revision),
            "review": latest if launch["review_id"] else None,
        }, headers={
            "Cache-Control": "no-store",
            "Content-Disposition": 'attachment; filename="staging-handover.json"',
        })

    @app.get("/internal/operations/production-review/history")
    async def review_history(request: Request, deployment: Deployment | None = None, git_revision: GitSHA | None = None):
        await require_reader(request)
        return {"reviews": await asyncio.to_thread(reviews.history, deployment, git_revision)}

    @app.get("/internal/operations/production-review/history/{review_id}")
    async def archived_review(request: Request, review_id: EvidenceHash):
        await require_reader(request)
        data = await asyncio.to_thread(reviews.by_id, review_id)
        if data is None:
            raise HTTPException(404, "readiness_review_not_found")
        return data

    @app.get("/internal/operations/gpu-fleet")
    async def gpu_fleet(request: Request):
        await require_reader(request)
        if not fleet:
            return {"state": "demo" if demo else "disconnected", "devices": []}
        return await fleet.read()

    async def read_review_body(request: Request, model, max_bytes=24_576):
        body = bytearray()
        try:
            async with asyncio.timeout(5):
                async for chunk in request.stream():
                    if len(body) + len(chunk) > max_bytes:
                        raise HTTPException(413, "readiness_report_too_large")
                    body.extend(chunk)
            return model.model_validate_json(body)
        except ValidationError as error:
            raise HTTPException(422, "invalid_readiness_report") from error
        except TimeoutError as error:
            raise HTTPException(408, "readiness_report_timeout") from error

    @app.post("/internal/operations/production-review", status_code=201)
    async def archive_review(request: Request):
        actor = await require_operator(request)
        review = await read_review_body(request, ProductionReview)
        if review.git_revision != code_revision:
            raise HTTPException(409, "readiness_report_revision_mismatch")
        return await asyncio.to_thread(reviews.save, review, actor)

    @app.patch("/internal/operations/production-review")
    async def update_checklist(request: Request):
        actor = await require_operator(request)
        update = await read_review_body(request, ChecklistUpdate)
        if update.git_revision != code_revision:
            raise HTTPException(409, "readiness_report_revision_mismatch")
        try:
            return await asyncio.to_thread(reviews.update_check, update, actor)
        except ReviewChanged as error:
            raise HTTPException(409, "readiness_review_changed") from error

    @app.post("/internal/operations/production-review/intake", status_code=201)
    async def ingest_report(request: Request):
        actor = await require_operator(request)
        intake = await read_review_body(request, ReportIntake, max_bytes=524_288)
        if intake.git_revision != code_revision:
            raise HTTPException(409, "readiness_report_revision_mismatch")
        try:
            updates = await asyncio.to_thread(compile_reports, intake)
            return await asyncio.to_thread(reviews.merge_checks, intake.git_revision, intake.deployment,
                                           intake.base_review, updates, actor)
        except ReviewChanged as error:
            raise HTTPException(409, "readiness_review_changed") from error
        except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError, IndexError) as error:
            raise HTTPException(422, "invalid_staging_source_report") from error

    @app.get("/internal/operations/benchmarks")
    async def benchmarks(request: Request, limit: Annotated[int, Query(ge=1, le=50)] = 20):
        await require_reader(request)
        return {"reports": await asyncio.to_thread(storage.benchmarks, limit)}

    @app.get("/internal/operations/benchmarks/{report_id}")
    async def benchmark_report(request: Request, report_id: str):
        await require_reader(request)
        report = await asyncio.to_thread(storage.benchmark, report_id)
        if report is None:
            raise HTTPException(404, "benchmark_not_found")
        return JSONResponse(report, headers={
            "Content-Disposition": f'attachment; filename="benchmark-{report["id"]}.json"',
            "Cache-Control": "no-store",
        })

    @app.post("/internal/operations/benchmarks/{revision}")
    async def benchmark(
        request: Request, revision: str, requests: Annotated[int, Query(ge=8, le=24)] = 8,
        concurrency: Annotated[int, Query(ge=1, le=4)] = 2,
    ):
        actor = await require_operator(request)
        if not allow_benchmarks:
            raise HTTPException(403, "synthetic_benchmarks_disabled")
        if revision not in revisions:
            raise HTTPException(404, "unknown_revision")
        if requests % 2:
            raise HTTPException(422, "requests_must_be_even_for_bilingual_balance")
        if concurrency > max_concurrent:
            raise HTTPException(422, "concurrency_exceeds_configured_limit")
        if work_lock.locked():
            raise HTTPException(429, "release_or_benchmark_in_progress", headers={"Retry-After": "1"})
        run_id = uuid4().hex
        async with work_lock:
            started = timestamp(time())
            state = await asyncio.to_thread(storage.store.status)
            if revision == state["active"] and not demo:
                raise HTTPException(409, "benchmark_requires_inactive_revision")
            token = uuid4().hex
            probe_gateway = inference_app(
                token=token, release_token="", backend=revisions[revision].backend,
                max_concurrent=concurrency, timeout_seconds=request_timeout,
            )
            result = None
            outcome = "timeout"
            try:
                async with asyncio.timeout(45):
                    async with httpx.AsyncClient(
                        transport=httpx.ASGITransport(app=probe_gateway), base_url="http://benchmark",
                        headers={"Authorization": f"Bearer {token}"},
                    ) as client:
                        result = await run(client, requests, concurrency, 2, run_label=f"ops-{revision}")
                outcome = "completed" if result["outcomes"].get("completed", 0) == requests else "incomplete"
            except TimeoutError:
                pass
            report = {
                "id": run_id, "revision": revision, "revision_fingerprint": storage.store.revisions[revision],
                "actor": actor, "started_at": started, "finished_at": timestamp(time()),
                "environment": "cpu-fixtures" if demo else "staging-synthetic", "outcome": outcome,
                "profile": {"requests": requests, "concurrency": concurrency, "warmup": 2},
                "result": result,
            }
            return await asyncio.to_thread(storage.save_benchmark, report)

    if demo:
        @app.post("/internal/operations/demo/sign-in")
        async def demo_sign_in(request: Request):
            await require_operator(request)
            body = bytearray()
            try:
                async with asyncio.timeout(5):
                    async for chunk in request.stream():
                        if len(body) + len(chunk) > 1024:
                            raise HTTPException(413, "demo_sign_in_too_large")
                        body.extend(chunk)
                entered = DemoSignIn.model_validate_json(body)
            except ValidationError as error:
                raise HTTPException(400, "invalid_demo_sign_in") from error
            except TimeoutError as error:
                raise HTTPException(408, "demo_sign_in_timeout") from error
            if (entered.username, entered.password) != (DEMO_USERNAME, DEMO_PASSWORD):
                raise HTTPException(401, "demo_credentials_rejected")
            return JSONResponse({"authenticated": True}, headers={"Cache-Control": "no-store"})

        _, _, cases = load_dataset(DATASETS["bilingual-holdout-v1"])
        document_probes = {
            row["language"]: (row["prompt"], row["expected"])
            for row in cases if row["id"].startswith("holdout-number-01-")
        }

        @app.post("/internal/operations/demo/probe/{language}")
        async def demo_probe(
            request: Request, language: Literal["en", "ar"],
            marker: Annotated[str, Header(alias="X-Operations-Console")],
            workload: Literal["nawa-fixture", "platform-probes"] = "nawa-fixture",
            kind: Literal["smoke", "document"] = "smoke",
        ):
            await require_operator(request)
            if kind == "document":
                prompt, expected = document_probes[language]
            else:
                _, prompt, expected = next(case for case in FIXTURES if case[0] == language)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://fixture",
                headers={"X-Operations-Console": marker, "X-Demo-Workload": workload},
            ) as client:
                response = await client.post("/v1/chat/completions", json={
                    "model": "local-test", "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 16,
                })
            if not response.is_success:
                detail = response.json().get("error", {}).get("category", "probe_failed")
                raise HTTPException(response.status_code, detail)
            output = response.json()["result"]
            return {"answer": output, "exact": output == expected, "revision": response.headers["x-model-revision"],
                    "workload": workload}
