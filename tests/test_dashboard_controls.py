import tempfile
import unittest
from pathlib import Path

import httpx

from platform_local.managed_gateway import build_managed_gateway
from platform_local.multi_model import MultiModelGateway
from platform_local.release_store import ReleaseStore
from platform_local.workloads import SharedWorkloadLimiter, WorkloadPolicy
from rehearsal.operations_demo import FixtureRevision
from test_inference_capabilities import CountedBackend
from test_operations_platform import configuration


PAYLOAD = {"model": "local-test", "messages": [{"role": "user", "content": "synthetic"}], "max_tokens": 8}
HEADERS = {"Authorization": "Bearer ops"}
POLICY = {"name": "documents", "subject": "app", "max_inflight": 2, "requests_per_minute": 100, "max_output_tokens": 32}


async def identity(request, role):
    token = request.headers.get("Authorization", "")
    if role == "inference":
        return "app" if token == "Bearer app" else None
    return "operator" if role == "release" and token == "Bearer ops" else None


class DashboardControlTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "state.sqlite"

    def app(self, **options):
        return build_managed_gateway(configuration(workloads=[POLICY], **options), self.path, identity,
                                     backend_factory=lambda spec: CountedBackend(spec.name), demo_workspace=True)

    def client(self, app):
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS)
        self.addAsyncCleanup(client.aclose)
        return client

    async def test_budget_change_enforces_token_limit_and_survives_restart(self):
        client = self.client(self.app())
        response = await client.patch("/internal/operations/controls/workloads/documents/budget", json={
            "version": 0, "tokens_per_minute": 30, "tokens_per_day": 1000, "note": "Local test budget"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["version"], 1)
        for expected in (200, 200, 429):
            result = await client.post("/v1/chat/completions", json=PAYLOAD, headers={"Authorization": "Bearer app"})
            self.assertEqual(result.status_code, expected)
        data = (await client.get("/internal/operations/controls")).json()
        self.assertEqual(data["workloads"][0]["tokens_last_minute"], 24)
        reopened = self.client(self.app())
        data = (await reopened.get("/internal/operations/controls")).json()
        self.assertEqual(data["workloads"][0]["tokens_per_minute"], 30)
        self.assertEqual(data["workloads"][0]["version"], 1)
        events = (await reopened.get("/internal/operations/controls/budget-history")).json()["events"]
        self.assertEqual(events[0]["detail"]["note"], "Local test budget")
        self.assertEqual(events[0]["actor"], "operator")

    async def test_budget_versions_and_approved_ceilings_are_enforced(self):
        conf = configuration(workloads=[{**POLICY, "tokens_per_minute": 20}])
        app = build_managed_gateway(conf, self.path, identity, backend_factory=lambda spec: CountedBackend())
        client = self.client(app)
        uri = "/internal/operations/controls/workloads/documents/budget"
        body = {"version": 0, "tokens_per_minute": 30, "note": "Too high"}
        self.assertEqual((await client.patch(uri, json=body)).status_code, 422)
        body["tokens_per_minute"] = 10
        self.assertEqual((await client.patch(uri, json=body)).status_code, 200)
        self.assertEqual((await client.patch(uri, json=body)).status_code, 409)
        self.assertEqual((await client.patch(uri, json={**body, "version": 1, "tokens_per_minute": None})).status_code, 422)

    async def test_reader_permissions_are_visible_and_mutations_remain_protected(self):
        async def scoped(request, role):
            return "reader" if role == "operations" else None
        app = build_managed_gateway(configuration(workloads=[POLICY], separate_operator_roles=True), self.path, scoped,
                                    backend_factory=lambda spec: CountedBackend())
        client = self.client(app)
        result = (await client.get("/internal/operations/controls")).json()
        self.assertEqual(result["permissions"], {"read": True, "operate": False, "validate": False, "promote": False})
        result = await client.patch("/internal/operations/controls/workloads/documents/budget", json={
            "version": 0, "tokens_per_minute": 10, "note": "Not allowed"})
        self.assertEqual(result.status_code, 401)
        result = await client.post("/internal/operations/controls/reviews/record-en", json={
            "version": 0, "decision": "reject", "note": "Not allowed"})
        self.assertEqual(result.status_code, 401)

    async def test_review_cannot_accept_wrong_or_conflicting_evidence(self):
        client = self.client(self.app())
        body = {"version": 0, "decision": "accept", "source": "S14", "note": "Checked record evidence"}
        path = "/internal/operations/controls/reviews/record-en"
        self.assertEqual((await client.post(path, json=body)).status_code, 422)
        body["source"] = "S28"
        accepted = await client.post(path, json=body)
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.json()["status"], "accepted")
        self.assertEqual((await client.post(path, json=body)).status_code, 409)
        path = "/internal/operations/controls/reviews/conflict-ar"
        self.assertEqual((await client.post(path, json={**body, "source": "S83"})).status_code, 422)
        self.assertEqual((await client.post(path, json={**body, "decision": "reject", "source": None})).status_code, 200)
        reopened = self.client(self.app())
        cases = (await reopened.get("/internal/operations/controls/reviews")).json()["cases"]
        self.assertEqual(next(item for item in cases if item["id"] == "record-en")["status"], "accepted")
        self.assertEqual(next(item for item in cases if item["id"] == "conflict-ar")["status"], "rejected")

    async def test_current_evidence_is_historical_measured_and_does_not_pass_staging(self):
        client = self.client(self.app())
        data = (await client.get("/internal/operations/controls")).json()
        self.assertEqual(data["local_evidence"]["quality"]["ar"]["matched"], 5)
        self.assertFalse(data["local_evidence"]["quality_gate_passed"])
        self.assertFalse(data["evidence_matches_revision"])
        self.assertEqual(data["local_evidence"]["live_staging_acceptance"], "pending")
        self.assertEqual((await client.get("/internal/operations/controls", headers={"Authorization": "invalid"})).status_code, 401)

    async def test_model_selector_lists_authorized_independent_deployments(self):
        apps = {alias: build_managed_gateway(configuration(public_model=alias), Path(self.temp.name)/(alias+".sqlite"), identity,
                                            backend_factory=lambda spec: CountedBackend()) for alias in ("documents", "assistant")}
        client = self.client(MultiModelGateway(apps))
        data = (await client.get("/models/documents/internal/operations/controls")).json()
        self.assertEqual({item["id"] for item in data["models"]}, {"documents", "assistant"})
        self.assertTrue(next(item for item in data["models"] if item["id"] == "documents")["current"])
        self.assertEqual(next(item for item in data["models"] if item["id"] == "assistant")["console_path"], "/models/assistant/operations/")

    async def test_shared_budget_edit_is_seen_by_peer_admission(self):
        store = ReleaseStore(self.path, "stable", {"stable": "x"})
        policy = WorkloadPolicy.model_validate(POLICY)
        first, second = [SharedWorkloadLimiter([policy], store, 10) for _ in range(2)]
        first.attach_store(store)
        second.attach_store(store)
        first.update_budget("documents", {"tokens_per_minute": 15, "tokens_per_day": None}, 0, "operator", "Tighten budget")
        self.assertEqual((await second.admit(second.get("app"), "request", reserved_tokens=16))[0], "workload_token_budget_exceeded")
