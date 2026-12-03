import tempfile
from pathlib import Path
from time import time
import unittest

import httpx

from platform_local.gpu_fleet import GpuFleet
from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.production_evidence import ATTESTED_CHECKS, CHECKLIST_KEYS, launch_review
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration


class GpuFleetTests(unittest.IsolatedAsyncioTestCase):
    async def test_live_inventory_normalizes_units_and_keeps_stale_separate(self):
        async def prometheus(request):
            self.assertEqual(request.url.path, "/api/v1/query")
            self.assertEqual(request.headers["Authorization"], "Bearer readonly")
            query = request.url.params["query"]
            if "timestamp" in query:
                values = [time() - 12, time() - 170]
            elif "FREE" in query:
                values = [24000, 23000]
            elif "USED" in query:
                values = [1000, 2000]
            else:
                self.assertIn("DCGM_FI_DEV_GPU_UTIL_RATIO", query)
                self.assertIn("private-inference-dcgm", query)
                values = [50, 35]
            rows = [{"metric": {"UUID": f"GPU-{i}", "Hostname": "gpu-node", "modelName": "L4"},
                     "value": [time(), str(value)]} for i, value in enumerate(values)]
            return httpx.Response(200, json={"status": "success", "data": {"resultType": "vector", "result": rows}})

        fleet = GpuFleet("https://prometheus.example", "readonly", transport=httpx.MockTransport(prometheus))
        result = await fleet.read()
        self.assertEqual(result["state"], "live")
        self.assertTrue(result["devices"][0]["current"])
        self.assertFalse(result["devices"][1]["current"])
        self.assertEqual(result["devices"][0]["used_mib"], 1000)
        self.assertEqual(result["devices"][0]["free_mib"], 24000)

    async def test_source_error_and_bad_tls_configuration(self):
        fleet = GpuFleet("https://prometheus.example", "readonly",
                         transport=httpx.MockTransport(lambda _: httpx.Response(503)))
        self.assertEqual((await fleet.read())["state"], "unavailable")
        with self.assertRaises(ValueError):
            GpuFleet("http://localhost", "readonly")


class StagingDashboardTests(unittest.IsolatedAsyncioTestCase):
    def test_launch_review_requires_signoff_and_current_staging_evidence(self):
        revision = "a" * 40
        checks = {
            name: {"status": "attested" if name in ATTESTED_CHECKS else "passed", "detail": "Verified in test"}
            for name in CHECKLIST_KEYS
        }
        review = {"id": "b" * 64, "report": {"git_revision": revision, "deployment": "gpu-staging", "checks": checks}}
        state = launch_review(review, revision, demo=False)
        self.assertEqual((state["recorded"], state["total"]), (5, 6))
        self.assertFalse(state["production_evidence_complete"])
        checks["Operational sign-off"] = {"status": "attested", "detail": "Staging owners"}
        self.assertTrue(launch_review(review, revision, demo=False)["production_evidence_complete"])
        self.assertFalse(launch_review(review, revision, demo=True)["production_evidence_complete"])
        stale = launch_review(review, "c" * 40, demo=False)
        self.assertEqual(stale["recorded"], 0)
        self.assertIsNone(stale["review_id"])

    async def test_intake_preserves_checks_and_archived_history(self):
        with tempfile.TemporaryDirectory() as temp:
            app = build_managed_gateway(
                configuration(), Path(temp) / "state.sqlite", LocalIdentity("app-test", "operator-test"),
                backend_factory=lambda spec: FixtureRevision(spec.name), demo_workspace=True,
            )
            auth = {"Authorization": "Bearer operator-test"}
            async with httpx.AsyncClient(base_url="https://test", transport=httpx.ASGITransport(app=app)) as client:
                base = "/internal/operations/production-review"
                self.assertEqual((await client.get("/internal/operations/gpu-fleet")).status_code, 401)
                self.assertEqual((await client.get("/internal/operations/gpu-fleet", headers=auth)).json()["state"], "demo")
                report = {"currency": "AED", "window_start": "2026-01-01T00:00:00Z", "window_end": "2026-01-02T00:00:00Z",
                          "total_charge": "5", "budget_exceeded": False,
                          "workloads": [{"charge": "5", "successful_requests": 250}]}
                payload = {"git_revision": "a" * 40, "deployment": "private-gpu", "base_review": None,
                           "kind": "cost", "reports": [report]}
                self.assertEqual((await client.post(base + "/intake", json=payload)).status_code, 401)
                invalid = {**payload, "reports": [{**report, "environment": "cpu-fixture"}]}
                self.assertEqual((await client.post(base + "/intake", json=invalid, headers=auth)).status_code, 422)
                revision = {**payload, "git_revision": "b" * 40}
                self.assertEqual((await client.post(base + "/intake", json=revision, headers=auth)).status_code, 409)
                first = (await client.post(base + "/intake", json=payload, headers=auth)).raise_for_status().json()
                self.assertIn("AED 20.0000", first["report"]["checks"]["Cost per 1,000 successful requests"]["detail"])
                self.assertEqual((await client.post(base + "/intake", json=payload, headers=auth)).status_code, 409)
                result = {"passed": True, "cases": [
                    {"passed": True, "language": lang, "inference_request_id": "c" * 32, "status": 200}
                    for lang in ("en", "ar")
                ]}
                updated = (await client.post(base + "/intake", json={
                    **payload, "kind": "nawa", "reports": [result], "base_review": first["id"],
                }, headers=auth)).raise_for_status().json()
                checks = updated["report"]["checks"]
                self.assertEqual(checks["NAWA document trace"]["status"], "passed")
                self.assertEqual(checks["Cost per 1,000 successful requests"]["status"], "passed")
                history = (await client.get(base + "/history", params={"deployment": "private-gpu"}, headers=auth)).raise_for_status().json()
                self.assertEqual([item["id"] for item in history["reviews"]], [updated["id"], first["id"]])
                older = (await client.get(base + "/history/" + first["id"], headers=auth)).raise_for_status().json()
                self.assertNotIn("NAWA document trace", older["report"]["checks"])
                self.assertEqual((await client.get(base + "/handover")).status_code, 401)
                export = (await client.get(base + "/handover", headers=auth)).raise_for_status()
                self.assertEqual(export.headers["cache-control"], "no-store")
                self.assertEqual(export.json()["environment"], "cpu-demo")
                self.assertEqual(export.json()["review"]["id"], updated["id"])
                self.assertFalse(export.json()["launch"]["production_evidence_complete"])
