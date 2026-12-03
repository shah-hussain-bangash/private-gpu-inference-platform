"""Run the dashboard and a persistent synthetic operations workspace on loopback."""

import os
from pathlib import Path

from fastapi import Request

from platform_local.benchmark import FIXTURES
from platform_local.managed_gateway import PlatformConfig, build_managed_gateway
from rehearsal.dashboard_app import create_app as dashboard
from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.loopback import git_revision


class FixtureRevision:
    def __init__(self, name: str):
        _, _, cases = load_dataset(DATASETS["bilingual-holdout-v1"])
        self.answers = {case["prompt"]: case["expected"] for case in cases}
        self.answers.update({prompt: expected for _, prompt, expected in FIXTURES})
        if name == "regressed":
            bad = next(case for case in cases if case["id"] == "holdout-source-01-ar")
            self.answers[bad["prompt"]] = "S14"

    async def ready(self):
        return True

    async def __call__(self, request):
        yield self.answers.get(request.messages[-1].content, "UNKNOWN")


async def fixture_identity(request: Request, role: str) -> str | None:
    if request.headers.get("X-Operations-Console") == "1":
        return f"cpu-fixture-{role}"
    return None


def create_app():
    revision, _ = git_revision()
    config = PlatformConfig.model_validate({
        "initial_revision": "stable",
        "code_revision": revision,
        "minimum_en": "1",
        "minimum_ar": "1",
        "enable_synthetic_benchmarks": True,
        "revisions": [
            {"name": name, "origin": f"http://127.0.0.1:{8100 + i}", "served_model": "cpu-fixture",
             "model_digest": f"sha256:{i:064x}", "runtime_digest": f"sha256:{0:064x}"}
            for i, name in enumerate(("stable", "candidate", "regressed"), 1)
        ],
    })
    db_path = Path(os.environ.get("PLATFORM_DEMO_OPERATIONS_DB", ".ops-demo.sqlite3"))
    app = dashboard(operations_console="/ops/operations/")
    app.mount("/ops", build_managed_gateway(
        config, db_path, fixture_identity, backend_factory=lambda spec: FixtureRevision(spec.name),
        demo_workspace=True,
    ))
    return app
