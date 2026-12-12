"""Dashboard model metadata, budget controls and evidence-backed human review."""

import asyncio
from contextlib import closing
import json
from pathlib import Path
from time import time
from typing import Annotated, Literal

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from platform_local.citation_verification import Fact, SourceFact, verify_citation
from platform_local.release_store import ReleaseConflict


LOCAL_EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "local-dashboard-2026-12-07.json"
Name = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]


class BudgetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=0)
    tokens_per_minute: int | None = Field(default=None, ge=1, le=1000000000)
    tokens_per_day: int | None = Field(default=None, ge=1, le=10000000000)
    note: str = Field(min_length=4, max_length=300)


    @field_validator("note", mode="before")
    @classmethod
    def normalize_note(cls, value):
        return value.strip() if isinstance(value, str) else value


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=0)
    decision: Literal["accept", "reject"]
    source: str | None = Field(default=None, pattern=r"^S[0-9]+$", max_length=32)
    note: str = Field(min_length=4, max_length=300)


    @field_validator("note", mode="before")
    @classmethod
    def normalize_note(cls, value):
        return value.strip() if isinstance(value, str) else value


async def bounded_body(request, schema):
    body = bytearray()
    try:
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                if len(body) + len(chunk) > 4096:
                    raise HTTPException(413, "control_body_too_large")
                body.extend(chunk)
        return schema.model_validate_json(body)
    except ValidationError as error:
        raise HTTPException(422, "invalid_control_request") from error
    except TimeoutError as error:
        raise HTTPException(408, "control_body_timeout") from error


class DocumentReviewQueue:
    def __init__(self, store, cases=()):
        self.store = store
        if len(cases) > 250:
            raise ValueError("Supply at most 250 versioned review cases.")
        with store.write() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS document_review_queue (
                    id TEXT PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL,
                    version BIGINT NOT NULL, actor TEXT, decided_at DOUBLE PRECISION,
                    selected_source TEXT, note TEXT
                );
            """)
            for case in cases:
                existing = db.execute("SELECT payload FROM document_review_queue WHERE id = ?", (case["id"],)).fetchone()
                if existing and json.loads(existing["payload"]) != case:
                    raise ValueError("Review evidence changed. Assign a new case ID.")
                # Trusted application-authored facts; never accept facts from the decision form.
                db.execute("INSERT INTO document_review_queue(id, payload, status, version) VALUES (?, ?, 'pending', 0) "
                           "ON CONFLICT(id) DO NOTHING", (case["id"], json.dumps(case)))

    def list(self):
        with closing(self.store.connect()) as db:
            return [{**json.loads(row["payload"]), **{key: row[key] for key in
                     ("status", "version", "actor", "decided_at", "selected_source", "note")}}
                    for row in db.execute("SELECT * FROM document_review_queue ORDER BY id LIMIT 250")]

    def decide(self, case_id, decision, actor):
        with self.store.write() as db:
            row = db.execute("SELECT * FROM document_review_queue WHERE id = ?", (case_id,)).fetchone()
            if row is None:
                raise KeyError(case_id)
            if row["version"] != decision.version or row["status"] != "pending":
                raise ReleaseConflict("review_version_conflict")
            case = json.loads(row["payload"])
            if decision.decision == "accept":
                claim = Fact(**case["claim"])
                facts = [SourceFact(item["source_id"], Fact(**item["fact"])) for item in case["evidence"]]
                if verify_citation(decision.source, claim, facts) != "verified":
                    raise ValueError("The selected source does not verify the claim without conflict.")
            db.execute("UPDATE document_review_queue SET status=?, version=version+1, actor=?, decided_at=?, "
                       "selected_source=?, note=? WHERE id=?",
                       ("accepted" if decision.decision == "accept" else "rejected", actor, time(),
                        decision.source if decision.decision == "accept" else None, decision.note, case_id))
        return next(item for item in self.list() if item["id"] == case_id)


def synthetic_review_cases():
    from dataclasses import asdict
    from rehearsal.structured_citation_replay import CASES
    return [{"id": f"{scenario}-{language}", "language": language,
             "claim": asdict(claim), "evidence": [asdict(item) for item in facts],
             "source_reference": "synthetic-citation-fixtures/" + scenario,
             "provenance": "synthetic-reviewed-facts", "reason": "Citation requires independent review"}
            for scenario, claim, facts, _, _, _ in CASES for language in ("en", "ar")]


def mount_dashboard_controls(app, *, store, config, workloads, require_reader, require_operator,
                             permissions, demo=False, review_cases=None):
    queue = DocumentReviewQueue(store, synthetic_review_cases() if demo else (review_cases or ()))
    app.state.document_review_queue = queue
    app.state.dashboard_reader = require_reader

    async def models(request):
        provider = getattr(app.state, "dashboard_model_catalog", None)
        if provider:
            return await provider(request)
        return [{"id": config.public_model, "console_path": None, "current": True}]

    @app.get("/internal/operations/controls")
    async def controls(request: Request):
        await require_reader(request)
        rows = await asyncio.to_thread(workloads.control_snapshot) if workloads else []
        evidence = json.loads(LOCAL_EVIDENCE.read_text(encoding="utf-8")) if LOCAL_EVIDENCE.is_file() else None
        return {
            "model": config.public_model, "models": await models(request),
            "context_window_tokens": config.context_window_tokens,
            "max_output_tokens": config.max_output_tokens, "max_concurrent": config.max_concurrent,
            "permissions": await permissions(request), "workloads": rows,
            "usage_basis": "synthetic fixture units" if demo else "upstream tokens and active reservations",
            "quota_storage": "shared PostgreSQL" if hasattr(store, "dsn") else "single-process counters with persisted budget policies",
            "local_evidence": evidence,
            "evidence_matches_revision": bool(evidence and evidence["git_revision"] == config.code_revision),
            "current_revision": config.code_revision,
            "review_queue": {"configured": demo or review_cases is not None, "synthetic": demo},
            "api_features": [
                {"name": "Text chat and streaming", "status": "implemented"},
                {"name": "Model discovery and per-model release controls", "status": "implemented"},
                {"name": "Token budgets and context checks", "status": "implemented"},
                {"name": "Tool calling", "status": "not implemented"},
                {"name": "Images and audio", "status": "not implemented"},
                {"name": "Embeddings", "status": "not implemented"},
                {"name": "Asynchronous batch jobs", "status": "not implemented"},
            ],
        }

    @app.patch("/internal/operations/controls/workloads/{name}/budget")
    async def budget(name: Name, request: Request):
        actor = await require_operator(request)
        body = await bounded_body(request, BudgetUpdate)
        if workloads is None or name not in workloads.base_policies:
            raise HTTPException(404, "unknown_workload")
        try:
            version = await asyncio.to_thread(workloads.update_budget, name,
                        body.model_dump(include={"tokens_per_minute", "tokens_per_day"}), body.version, actor, body.note)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return {"version": version}

    @app.get("/internal/operations/controls/budget-history")
    async def history(request: Request):
        await require_reader(request)
        if workloads is None:
            return {"events": []}
        def read():
            with closing(store.connect()) as db:
                return [{**dict(row), "detail": json.loads(row["detail"])} for row in db.execute(
                    "SELECT * FROM workload_budget_events ORDER BY seq DESC LIMIT 50")]
        return {"events": await asyncio.to_thread(read)}

    @app.get("/internal/operations/controls/reviews")
    async def reviews(request: Request):
        await require_reader(request)
        return {"cases": await asyncio.to_thread(queue.list), "synthetic": demo}

    @app.post("/internal/operations/controls/reviews/{case_id}")
    async def decide(case_id: Name, request: Request):
        actor = await require_operator(request)
        body = await bounded_body(request, ReviewDecision)
        try:
            return await asyncio.to_thread(queue.decide, case_id, body, actor)
        except KeyError as error:
            raise HTTPException(404, "review_not_found") from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
