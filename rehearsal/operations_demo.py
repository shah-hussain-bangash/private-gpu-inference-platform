"""Run the dashboard and a persistent synthetic operations workspace on loopback."""

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import HTTPException, Request

from platform_local.benchmark import FIXTURES
from platform_local.managed_gateway import PlatformConfig, build_managed_gateway
from rehearsal.dashboard_app import create_app as dashboard
from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.loopback import git_revision


class FixtureRevision:
    def __init__(self, name: str):
        _, _, cases = load_dataset(DATASETS["bilingual-holdout-v1"])
        self.unavailable = False
        self.answers = {case["prompt"]: case["expected"] for case in cases}
        self.answers.update({prompt: expected for _, prompt, expected in FIXTURES})
        if name == "regressed":
            bad = next(case for case in cases if case["id"] == "holdout-source-01-ar")
            self.answers[bad["prompt"]] = "S14"

    async def ready(self):
        return not self.unavailable

    async def count_prompt_tokens(self, request):
        # Exact deterministic fixture units, not a tokenizer for a real model.
        return 4 + sum(len(message.content) + 8 for message in request.messages)

    async def __call__(self, request):
        if self.unavailable:
            raise RuntimeError("Synthetic endpoint unavailable")
        answer = self.answers.get(request.messages[-1].content, "UNKNOWN")
        prompt_units = await self.count_prompt_tokens(request)
        request._usage = {"prompt_tokens": prompt_units, "completion_tokens": len(answer),
                          "total_tokens": prompt_units + len(answer)}
        yield answer


async def fixture_identity(request: Request, role: str) -> str | None:
    if request.headers.get("X-Operations-Console") == "1":
        if role == "inference" and request.headers.get("X-Demo-Workload") == "platform-probes":
            return "cpu-platform-probes"
        return f"cpu-fixture-{role}"
    return None


def create_app():
    revision, _ = git_revision()
    config = PlatformConfig.model_validate({
        "initial_revision": "stable",
        "code_revision": revision,
        "minimum_en": "1",
        "minimum_ar": "1",
        "category_minima": {"citation": "1"},
        "enable_synthetic_benchmarks": True,
        "workloads": [
            {"name": "nawa-fixture", "subject": "cpu-fixture-inference", "max_inflight": 1,
             "requests_per_minute": 12, "max_output_tokens": 64},
            {"name": "platform-probes", "subject": "cpu-platform-probes", "max_inflight": 1,
             "requests_per_minute": 6, "max_output_tokens": 32},
        ],
        "monitoring_interval_seconds": 2,
        "canary": {"max_percent": 25, "minimum_samples": 5},
        "revisions": [
            {"name": name, "origin": f"http://127.0.0.1:{8100 + i}", "served_model": "cpu-fixture",
             "model_digest": f"sha256:{i:064x}", "runtime_digest": f"sha256:{0:064x}"}
            for i, name in enumerate(("stable", "candidate", "regressed"), 1)
        ],
    })
    db_path = Path(os.environ.get("PLATFORM_DEMO_OPERATIONS_DB", ".ops-demo.sqlite3"))
    app = dashboard(operations_console="/ops/operations/")
    fixtures = {spec.name: FixtureRevision(spec.name) for spec in config.revisions}
    managed = build_managed_gateway(
        config, db_path, fixture_identity, backend_factory=lambda spec: fixtures[spec.name], demo_workspace=True,
    )

    @managed.post("/internal/operations/demo/readiness/{action}")
    async def readiness_drill(request: Request, action: Literal["interrupt", "recover"]):
        if not await fixture_identity(request, "release"):
            raise HTTPException(401, "operator_required")
        if action == "recover":
            for backend in fixtures.values():
                backend.unavailable = False
            return {"interrupted": False}
        active = (await asyncio.to_thread(managed.state.release_store.status))["active"]
        fixtures[active].unavailable = True
        return {"interrupted": True, "revision": active}

    @asynccontextmanager
    async def demo_lifespan(_app):
        async with managed.router.lifespan_context(managed):
            yield

    app.mount("/ops", managed)
    app.router.lifespan_context = demo_lifespan
    return app
