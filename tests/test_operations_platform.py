import tempfile
import unittest
from pathlib import Path

import httpx

from platform_local.gateway import Observation
from platform_local.incidents import IncidentStore, OperationsMonitor
from platform_local.managed_gateway import PlatformConfig, build_managed_gateway
from platform_local.operations_store import OperationsStore
from platform_local.platform_auth import LocalIdentity
from platform_local.release_store import ReleaseStore
from rehearsal.operations_demo import FixtureRevision, fixture_identity


APP_HEADERS = {"Authorization": "Bearer app-test"}
OPS_HEADERS = {"Authorization": "Bearer operator-test"}


def configuration(**options):
    return PlatformConfig.model_validate({
        "initial_revision": "stable", "minimum_ar": "1", "minimum_en": "1",
        "code_revision": "a" * 40, **options,
        "revisions": [
            {"name": name, "origin": f"http://127.0.0.1:{8800 + index}", "served_model": "test",
             "model_digest": f"sha256:{index:064x}", "runtime_digest": f"sha256:{0:064x}"}
            for index, name in enumerate(("stable", "candidate", "regressed"), 1)
        ],
    })


class OperationsStoreTests(unittest.TestCase):
    def test_slo_window_counts_failures_and_deduplicates_request_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            store = OperationsStore(ReleaseStore(Path(temp) / "state.sqlite", "stable", {"stable": "x"}))
            good = Observation("a", "stable", "completed", True, 30, 10)
            slow = Observation("b", "stable", "completed", True, 70, 40)
            rejected = Observation("c", "stable", "capacity_exceeded", False, 5, None)
            for index, item in enumerate((good, slow, rejected, good)):
                store.observe(item, now=1000 + index)
            store.observe(Observation("old", "stable", "completed", False, 800, 400), now=500)
            m = store.telemetry(5, now=1010)
        self.assertEqual(m["request_count"], 3)
        self.assertEqual(m["success_percent"], 66.67)
        self.assertEqual(m["p95_gateway_duration_ms"], 70)
        self.assertEqual(m["p95_first_delta_ms"], 40)
        self.assertEqual(sum(x["unsuccessful"] for x in m["traffic"]), 1)


class OperationsPlatformTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "workspace.sqlite"

    async def client(self, **options):
        app = build_managed_gateway(
            configuration(**options), self.db, LocalIdentity("app-test", "operator-test"),
            backend_factory=lambda spec: FixtureRevision(spec.name),
        )
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://fixture")
        self.addAsyncCleanup(client.aclose)
        return client

    async def release(self, client, action, revision, generation):
        return await client.post(
            f"/internal/releases/{action}", json={"revision": revision},
            headers={**OPS_HEADERS, "X-Release-Generation": str(generation)},
        )

    async def test_console_shows_seventeen_capabilities_with_evidence(self):
        client = await self.client()
        page = (await client.get("/operations/")).raise_for_status()
        self.assertEqual(page.text.count('class="capability-card"'), 17)
        self.assertEqual(page.text.count('data-capability-status="cpu"'), 10)
        self.assertEqual(page.text.count('data-capability-status="staging"'), 7)
        self.assertEqual(page.text.count("<summary>Evidence and next step</summary>"), 17)
        for workspace in ("overview", "incidents", "diagnostics", "workloads", "catalog", "benchmarks", "production-readiness", "capabilities", "roadmap", "audit"):
            self.assertEqual(page.text.count(f'data-workspace="{workspace}"'), 1)

    async def test_console_roadmap_and_view_finder_are_available(self):
        client = await self.client()
        page = (await client.get("/operations/")).raise_for_status()
        self.assertIn('id="development-plan-dashboard"', page.text)
        self.assertIn('assets/development-plan.js', page.text)
        plan = (await client.get('/internal/operations/development-plan', headers=OPS_HEADERS)).raise_for_status().json()
        self.assertEqual(len(plan['phases']), 7)
        self.assertEqual(plan['authority'], 'none')
        self.assertIn('href="#roadmap"', page.text)
        self.assertIn('id="view-finder"', page.text)
        self.assertIn('id="telemetry-state"', page.text)
        self.assertIn('aria-controls="operations-navigation" aria-expanded="false"', page.text)
        self.assertIn('id="traffic-reading" hidden', page.text)

    async def test_console_serves_both_webp_images(self):
        client = await self.client()
        page = await client.get("/operations/")
        css = (await client.get("/operations/assets/ops.css")).raise_for_status().text
        theme = (await client.get("/operations/assets/workspace-theme.css")).raise_for_status()
        self.assertIn("text/css", theme.headers["content-type"])
        self.assertIn('./assets/workspace-theme.css', page.text)
        self.assertIn('class="access-art"', page.text)
        self.assertIn('class="brand sidebar-brand"', page.text)
        self.assertIn('id="recent-release-events"', page.text)
        for asset in ("compute-facility.webp", "accelerator-fins.webp", "gpu-mark.webp",
                      "signin-hardware.webp", "overview-fan.webp"):
            self.assertTrue("./assets/" + asset in page.text or "./" + asset in css)
            image = (await client.get("/operations/assets/" + asset)).raise_for_status()
            self.assertEqual(image.headers["content-type"], "image/webp")
            self.assertTrue(image.content.startswith(b"RIFF"))

    async def test_console_sign_in_verifies_the_release_operator(self):
        client = await self.client()
        page = (await client.get("/operations/")).raise_for_status().text
        self.assertIn("GPU Operations | Private inference platform", page)
        self.assertIn('id="operator-console" hidden', page)
        self.assertIn('<template id="operator-sign-in-template">', page)
        self.assertIn('<template id="demo-sign-in-template">', page)
        self.assertNotIn("demo_credentials", (await client.get("/operations/config")).json())
        self.assertEqual((await client.post("/internal/operations/demo/sign-in", json={})).status_code, 404)
        logo = (await client.get("/operations/assets/gpu-mark.webp")).raise_for_status()
        self.assertEqual(logo.headers["content-type"], "image/webp")
        self.assertTrue(logo.content.startswith(b"RIFF"))
        path = "/internal/operations/session"
        self.assertEqual((await client.get(path)).status_code, 401)
        self.assertEqual((await client.get(path, headers=APP_HEADERS)).status_code, 401)
        self.assertEqual((await client.get(path, headers={"Authorization": "Bearer invalid"})).status_code, 401)
        session = (await client.get(path, headers=OPS_HEADERS)).raise_for_status()
        self.assertTrue(session.json()["authenticated"])
        self.assertEqual(session.json()["permissions"], {"read": True, "operate": True, "validate": True, "promote": True})
        self.assertEqual(session.headers["cache-control"], "no-store")

    async def test_demo_sign_in_uses_fixture_credentials(self):
        app = build_managed_gateway(
            configuration(), self.db, fixture_identity,
            backend_factory=lambda spec: FixtureRevision(spec.name), demo_workspace=True,
        )
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://fixture") as client:
            config = (await client.get("/operations/config")).json()
            credentials = config["demo_credentials"]
            page = (await client.get("/operations/")).text
            self.assertIn('for="demo-username">Username', page)
            self.assertIn('for="demo-password">Password', page)
            endpoint = "/internal/operations/demo/sign-in"
            self.assertEqual((await client.post(endpoint, json=credentials)).status_code, 401)
            marker = {"X-Operations-Console": "1"}
            invalid = await client.post(endpoint, headers=marker, json={**credentials, "password": "wrong"})
            self.assertEqual(invalid.status_code, 401)
            self.assertNotIn("wrong", invalid.text)
            valid = (await client.post(endpoint, headers=marker, json=credentials)).raise_for_status()
            self.assertEqual(valid.json(), {"authenticated": True})
            self.assertEqual(valid.headers["cache-control"], "no-store")

    async def test_workstation_archive_is_operator_only(self):
        client = await self.client()
        endpoint = "/internal/operations/workstation-evidence"
        self.assertEqual((await client.get(endpoint)).status_code, 401)
        self.assertEqual((await client.get(endpoint, headers=APP_HEADERS)).status_code, 401)
        result = (await client.get(endpoint, headers=OPS_HEADERS)).raise_for_status()
        self.assertEqual(result.headers["cache-control"], "no-store")
        self.assertEqual(result.json()["session"]["provenance"], "operator-selected-gpu")

    async def test_telemetry_is_authorized_and_survives_gateway_rebuild(self):
        client = await self.client()
        endpoint = "/internal/operations/overview"
        self.assertEqual((await client.get(endpoint, headers=APP_HEADERS)).status_code, 401)
        self.assertEqual((await client.get("/operations/")).status_code, 200)
        for streaming in (False, True):
            response = await client.post("/v1/chat/completions", headers=APP_HEADERS, json={
                "model": "local-test", "messages": [{"role": "user", "content": "synthetic marker"}],
                "stream": streaming,
            })
            self.assertEqual(response.status_code, 200)
        new_client = await self.client()
        data = (await new_client.get(endpoint, headers=OPS_HEADERS)).raise_for_status().json()
        self.assertEqual(data["telemetry"]["by_outcome"], {"completed": 2})
        self.assertEqual(data["telemetry"]["by_revision"], {"stable": 2})
        self.assertTrue(data["slo"]["success_target_met"])
        self.assertIsNotNone(data["telemetry"]["p95_first_delta_ms"])
        self.assertEqual(len(data["health"]), 3)

    async def test_candidate_validation_blocks_an_isolated_citation_regression(self):
        client = await self.client(minimum_ar="0.90", category_minima={"citation": "1"})
        response = await self.release(client, "validate", "regressed", 0)
        self.assertEqual(response.status_code, 422)
        validation = response.json()["validation"]
        self.assertEqual(validation["scores"]["ar"]["matched"], 11)
        self.assertEqual(validation["scores_by_category"]["citation"]["ar"]["matched"], 3)
        self.assertFalse(validation["scores_by_category"]["citation"]["ar"]["accuracy_threshold_met"])
        promoted = await self.release(client, "promote", "regressed", 1)
        self.assertEqual(promoted.status_code, 409)
        self.assertEqual((await client.get("/internal/releases", headers=OPS_HEADERS)).json()["active"], "stable")
        self.assertEqual((await client.get("/internal/releases/quality", headers=APP_HEADERS)).status_code, 401)
        await self.release(client, "validate", "candidate", 1)
        await self.release(client, "promote", "candidate", 2)
        decisions = (await client.get("/internal/releases/quality", headers=OPS_HEADERS)).raise_for_status().json()["events"]
        self.assertEqual([(row["action"], row["revision"]) for row in decisions],
                         [("validate", "candidate"), ("validate", "regressed")])
        self.assertEqual(decisions[-1]["detail"]["scores_by_category"], validation["scores_by_category"])

    async def test_release_controls_and_persisted_benchmarks(self):
        client = await self.client(enable_synthetic_benchmarks=True)
        rejected = await self.release(client, "validate", "regressed", 0)
        self.assertEqual(rejected.status_code, 422)
        self.assertEqual(rejected.json()["validation"]["scores"]["ar"]["matched"], 11)
        active = await client.post("/internal/operations/benchmarks/stable", headers=OPS_HEADERS)
        self.assertEqual(active.status_code, 409)
        good = await self.release(client, "validate", "candidate", 1)
        self.assertEqual(good.status_code, 200)
        benchmark = (await client.post(
            "/internal/operations/benchmarks/candidate?requests=8&concurrency=2", headers=OPS_HEADERS,
        )).raise_for_status().json()
        self.assertEqual(benchmark["environment"], "staging-synthetic")
        self.assertEqual(benchmark["result"]["exact_match"]["ar"], {"attempted": 4, "matched": 4})
        self.assertEqual((await self.release(client, "promote", "candidate", 2)).json()["active"], "candidate")
        rebuilt = await self.client(enable_synthetic_benchmarks=True)
        report = (await rebuilt.get(
            "/internal/operations/benchmarks/" + benchmark["id"], headers=OPS_HEADERS,
        )).raise_for_status()
        self.assertEqual(report.json(), benchmark)
        self.assertIn("attachment", report.headers["content-disposition"])
        self.assertEqual((await self.release(rebuilt, "rollback", "stable", 3)).json()["active"], "stable")

    async def test_benchmarks_are_disabled_by_default(self):
        client = await self.client()
        response = await client.post("/internal/operations/benchmarks/candidate", headers=OPS_HEADERS)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "synthetic_benchmarks_disabled")

    async def test_request_diagnostics_preserve_exact_id_and_redact_payloads(self):
        client = await self.client()
        response = (await client.post("/v1/chat/completions", headers=APP_HEADERS, json={
            "model": "local-test", "messages": [{"role": "user", "content": "unlogged-sensitive-marker"}],
        })).raise_for_status()
        request_id = response.headers["x-request-id"]
        url = "/internal/operations/requests"
        self.assertEqual((await client.get(url, headers=APP_HEADERS)).status_code, 401)
        requested = (await client.get(
            url, headers=OPS_HEADERS, params={"request_id": request_id, "outcome": "completed"},
        )).raise_for_status()
        self.assertNotIn("unlogged-sensitive-marker", requested.text)
        sample, = requested.json()["requests"]
        self.assertEqual(sample["request_id"], request_id)
        self.assertEqual(sample["revision"], "stable")
        missing = await client.get(url, headers=OPS_HEADERS, params={"request_id": "0" * 32})
        self.assertEqual(missing.json()["requests"], [])

    async def test_readiness_alert_is_debounced_acknowledged_and_resolved(self):
        client = await self.client()
        revisions = self._revision_fingerprints()
        operations = OperationsStore(ReleaseStore(self.db, "stable", revisions))
        ledger = IncidentStore(operations)
        healthy = True

        async def ready(_revision):
            return healthy

        monitor = OperationsMonitor(
            operations, ledger, ready, target_success=99, target_p95_ms=2000, interval_seconds=2,
        )
        self.assertEqual((await client.get("/internal/operations/incidents", headers=APP_HEADERS)).status_code, 401)
        healthy = False
        await monitor.sample()
        self.assertEqual(ledger.list()["open_count"], 0)
        await monitor.sample()
        incident, = ledger.list()["incidents"]
        url = "/internal/operations/incidents/" + incident["id"] + "/acknowledge"
        acknowledged = (await client.post(url, headers=OPS_HEADERS)).raise_for_status().json()
        self.assertEqual(acknowledged["acknowledged_by"], "local-release")
        self.assertEqual(ledger.acknowledge(incident["id"], "different")["acknowledged_by"], "local-release")
        healthy = True
        await monitor.sample()
        self.assertEqual(ledger.list()["open_count"], 1)
        await monitor.sample()
        restored = IncidentStore(OperationsStore(ReleaseStore(self.db, "stable", revisions))).list()
        self.assertEqual(restored["open_count"], 0)
        self.assertIsNotNone(restored["incidents"][0]["resolved_at"])

    @staticmethod
    def _revision_fingerprints():
        from platform_local.managed_gateway import fingerprint
        return {
            spec.name: fingerprint(spec.model_dump(exclude={"upstream_token_env"}))
            for spec in configuration().revisions
        }

    async def test_low_sample_does_not_close_service_target_incidents(self):
        await self.client()
        operations = OperationsStore(ReleaseStore(self.db, "stable", self._revision_fingerprints()))
        ledger = IncidentStore(operations)

        async def ready(_revision):
            return True

        monitor = OperationsMonitor(
            operations, ledger, ready, target_success=99, target_p95_ms=100, interval_seconds=2, min_samples=2,
        )
        for index in range(2):
            operations.observe(Observation(f"slow-{index}", "stable", "completed", False, 500, 20))
        operations.observe(Observation("failure", "stable", "backend_failure", False, 600, None))
        await monitor.sample()
        await monitor.sample()
        self.assertEqual({item["signal"] for item in ledger.list()["incidents"]},
                         {"gateway_latency", "request_success"})
        monitor.min_samples = 10
        await monitor.sample()
        await monitor.sample()
        self.assertEqual(ledger.list()["open_count"], 2)

    async def test_production_review_archives_only_same_revision_and_requires_operator(self):
        from platform_local.production_evidence import CHECKS

        client = await self.client()
        endpoint = "/internal/operations/production-review"
        report = {"schema_version": 1, "deployment": "gpu-staging", "git_revision": "a" * 40,
                  "checks": {name: {} for name in CHECKS}}
        self.assertEqual((await client.get(endpoint, headers=APP_HEADERS)).status_code, 401)
        self.assertEqual((await client.post(endpoint, headers=APP_HEADERS, json=report)).status_code, 401)
        self.assertEqual((await client.get(endpoint, headers=OPS_HEADERS)).json()["latest"], None)
        wrong = {**report, "git_revision": "b" * 40}
        self.assertEqual((await client.post(endpoint, headers=OPS_HEADERS, json=wrong)).status_code, 409)
        first = (await client.post(endpoint, headers=OPS_HEADERS, json=report)).raise_for_status().json()
        second = (await client.post(endpoint, headers=OPS_HEADERS, json=report)).raise_for_status().json()
        self.assertEqual(first["id"], second["id"])
        reopened = await self.client()
        archive = (await reopened.get(endpoint, headers=OPS_HEADERS)).raise_for_status().json()["latest"]
        self.assertEqual(archive["tracks"], {"gpu": "pending", "recovery_cost": "pending", "staging": "pending"})
        self.assertEqual(archive["actor"], "local-release")

    async def test_handover_export_is_operator_only_and_payload_free(self):
        client = await self.client()
        await client.post("/v1/chat/completions", headers=APP_HEADERS, json={
            "model": "local-test", "messages": [{"role": "user", "content": "private-marker"}],
            "stream": False,
        })
        await self.release(client, "validate", "candidate", 0)
        endpoint = "/internal/operations/handover?minutes=15"
        self.assertEqual((await client.get(endpoint, headers=APP_HEADERS)).status_code, 401)
        response = (await client.get(endpoint, headers=OPS_HEADERS)).raise_for_status()
        self.assertIn("attachment", response.headers["content-disposition"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        snapshot = response.json()
        self.assertEqual(snapshot["release"]["active"], "stable")
        self.assertEqual(snapshot["telemetry"]["window_minutes"], 15)
        self.assertEqual(snapshot["telemetry"]["completed_count"], 1)
        self.assertEqual(snapshot["recent_release_actions"][0]["action"], "validate")
        self.assertIsNone(snapshot["production_review"])
        for token in ("private-marker", "app-test", "operator-test"):
            self.assertNotIn(token, response.text)
