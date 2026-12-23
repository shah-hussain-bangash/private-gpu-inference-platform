import json
import os
from pathlib import Path
import tempfile
from time import time
import unittest

import httpx

from deploy.managed_stage import render_bundle
from platform_local.alert_delivery import AlertOutbox
from platform_local.incidents import Alert, IncidentStore
from platform_local.managed_gateway import build_managed_gateway
from platform_local.operations_store import OperationsStore
from platform_local.workloads import WorkloadLimiter, WorkloadPolicy
from rehearsal.model_manifest import model_manifest
from rehearsal.operations_demo import FixtureRevision
from rehearsal.state_backup import backup_state
from rehearsal.workload_smoke import run_workload
from test_operations_platform import configuration


POLICIES = [
    {"name": "nawa", "subject": "id-nawa", "max_inflight": 1, "requests_per_minute": 1, "max_output_tokens": 32},
    {"name": "other", "subject": "id-other", "max_inflight": 1, "requests_per_minute": 4, "max_output_tokens": 16},
]
WIRE = {"model": "local-test", "messages": [{"role": "user", "content": "PRIVATE-PAYLOAD"}], "max_tokens": 16}


def headers(token):
    return {"Authorization": f"Bearer {token}"}


async def identity(request, role):
    token = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if role == "release":
        return "operator" if token == "ops" else None
    if role == "metrics":
        return "scraper" if token == "scraper" else None
    return {"nawa": "id-nawa", "other": "id-other", "unenrolled": "id-none"}.get(token)


class EnterpriseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "managed.sqlite"

    async def app_client(self, **options):
        gateway = build_managed_gateway(
            configuration(**options), self.db, identity, backend_factory=lambda spec: FixtureRevision(spec.name),
        )
        client = httpx.AsyncClient(base_url="http://fixture", transport=httpx.ASGITransport(app=gateway))
        self.addAsyncCleanup(client.aclose)
        return gateway, client

    async def test_workload_quotas_and_prometheus_reader_role(self):
        _, client = await self.app_client(workloads=POLICIES, metrics_reader_only=True)

        async def run(token, **overrides):
            return await client.post("/v1/chat/completions", headers=headers(token), json={**WIRE, **overrides})

        self.assertEqual((await run("unenrolled")).status_code, 403)
        self.assertEqual((await run("nawa", stream=True)).status_code, 200)
        limited = await run("nawa")
        self.assertEqual(limited.status_code, 429)
        self.assertGreater(int(limited.headers["retry-after"]), 1)
        self.assertEqual((await run("other", max_tokens=17)).status_code, 422)
        self.assertEqual((await run("other")).status_code, 200)
        listed = (await client.get("/internal/operations/workloads", headers=headers("ops"))).raise_for_status()
        self.assertNotIn("id-nawa", listed.text)
        by_name = {row["name"]: row for row in listed.json()["workloads"]}
        self.assertEqual(by_name["nawa"]["admitted_last_minute"], 1)
        self.assertEqual(by_name["nawa"]["observed_requests"], 2)
        self.assertEqual(by_name["other"]["admitted_last_minute"], 1)
        self.assertEqual(by_name["other"]["inflight"], 0)
        scrape = "/internal/operations/metrics"
        self.assertEqual((await client.get(scrape, headers=headers("ops"))).status_code, 401)
        self.assertEqual((await client.get("/internal/releases", headers=headers("scraper"))).status_code, 401)
        result = (await client.get(scrape, headers=headers("scraper"))).raise_for_status()
        self.assertIn('gpuops_workload_inflight{workload="nawa"} 0', result.text)
        self.assertIn('gpuops_requests_in_window{outcome="workload_rate_exceeded"} 1', result.text)
        self.assertNotIn("PRIVATE-PAYLOAD", result.text)

    async def test_bilingual_workload_client_records_synthetic_routing(self):
        _, client = await self.app_client(workloads=[{**POLICIES[0], "requests_per_minute": 30}])
        client.headers.update(headers("nawa"))
        result = await run_workload(client)
        self.assertTrue(result["synthetic"])
        self.assertEqual(result["exact_matches"], 24)
        self.assertEqual({case["serving_revision"] for case in result["requests"]}, {"stable"})
        self.assertNotIn("46-day", json.dumps(result))

    async def test_alerts_retry_in_order_across_outbox_reopen(self):
        app, _ = await self.app_client()
        store = app.state.release_store
        outbox = AlertOutbox(store, "https://receiver.invalid/events", "test-alert-token")
        incident_store = IncidentStore(OperationsStore(store), outbox)
        action = Alert("critical", "Test outage", "No payload in webhook")
        incident_store.update({"serving_readiness": action})
        incident_store.update({"serving_readiness": action})
        incident_store.update({"serving_readiness": None})
        self.assertEqual(outbox.summary()["pending"], 2)
        received = []

        def handle(request):
            self.assertEqual(request.headers["Authorization"], "Bearer test-alert-token")
            body = json.loads(request.content)
            received.append((request.headers["idempotency-key"], body))
            self.assertNotIn("No payload in webhook", request.content.decode())
            return httpx.Response(503 if len(received) == 1 else 200)

        now = time() + 1
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            self.assertTrue(await outbox.dispatch_one(client, now=now))
            self.assertFalse(await outbox.dispatch_one(client, now=now + 1))
            reopened = AlertOutbox(store, "https://receiver.invalid/events", "test-alert-token")
            self.assertTrue(await reopened.dispatch_one(client, now=now + 6))
            self.assertTrue(await reopened.dispatch_one(client, now=now + 6))
        self.assertEqual([row[1]["transition"] for row in received], ["opened", "opened", "resolved"])
        self.assertEqual(received[0][0], received[1][0])
        self.assertEqual(reopened.summary()["delivered"], 2)

    async def test_backup_is_recoverable_and_refuses_overwrite(self):
        await self.app_client()
        destination = self.db.with_name("snapshot.sqlite")
        receipt = backup_state(self.db, destination)
        self.assertTrue(receipt["release_state_preserved"])
        if os.name == "posix":
            self.assertEqual(destination.stat().st_mode & 0o777, 0o600)
            self.assertEqual(receipt["publication"]["directory_sync"], "completed")
        else:
            self.assertIsNone(receipt["permissions"]["posix_mode"])
            self.assertFalse(receipt["permissions"]["windows_acl_verified"])
            self.assertEqual(receipt["publication"]["directory_sync"], "not-supported-by-this-implementation")
        self.assertEqual(len(receipt["sha256"]), 64)
        with self.assertRaises(FileExistsError):
            backup_state(self.db, destination)


class PipelineTests(unittest.TestCase):
    def test_quota_window_and_capacity_are_independent(self):
        limiter = WorkloadLimiter([WorkloadPolicy.model_validate(row) for row in POLICIES])
        nawa = limiter.get("id-nawa")
        other = limiter.get("id-other")
        self.assertEqual(nawa.acquire(now=60), (None, 0))
        self.assertEqual(nawa.acquire(now=60), ("workload_concurrency_exceeded", 1))
        self.assertEqual(other.acquire(now=60), (None, 0))
        nawa.release()
        self.assertEqual(nawa.acquire(now=61), ("workload_rate_exceeded", 59))
        self.assertEqual(nawa.acquire(now=120), (None, 0))

    def test_manifest_detects_unreviewed_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp)
            (model / "config.json").write_text("{}")
            weights = model / "weights.safetensors"
            weights.write_bytes(b"first")
            runtime = "registry.example/vllm@sha256:" + "b" * 64
            first = model_manifest(model, runtime)
            weights.write_bytes(b"other")
            self.assertNotEqual(first, model_manifest(model, runtime))

    def test_manifest_refuses_model_symlink_when_creation_is_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp)
            (model / "config.json").write_text("{}")
            weights = model / "weights.safetensors"
            weights.write_bytes(b"synthetic")
            runtime = "registry.example/vllm@sha256:" + "b" * 64
            try:
                (model / "alias").symlink_to(weights)
            except OSError as error:
                if os.name == "nt" and getattr(error, "winerror", None) == 1314:
                    self.skipTest("Windows symlink privilege unavailable; hashing test ran separately.")
                raise
            with self.assertRaises(ValueError):
                model_manifest(model, runtime)

    def test_staging_bundle_requires_https_and_workload_enrollment(self):
        image = "registry.example/gateway@sha256:" + "a" * 64
        conf = configuration(workloads=POLICIES)
        with self.assertRaises(ValueError):
            render_bundle(conf, namespace="private-staging", image=image)
        for item in conf.revisions:
            item.origin = "https://" + item.name + ".example"
        output = render_bundle(conf, namespace="private-staging", image=image)
        self.assertIn(image, output)
        self.assertEqual(output.count("namespace: private-staging"), 4)
        self.assertIn("managed-inference-config", output)
        self.assertIn("nawa", output)
