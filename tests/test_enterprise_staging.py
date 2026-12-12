import asyncio
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
import json
from importlib.util import find_spec
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from deploy.enterprise_stage import render
from platform_local.catalog_signature import verify_catalog
from platform_local.managed_gateway import build_managed_gateway
from platform_local.release_store import ReleaseStore
from platform_local.shared_state import PostgresReleaseStore
from platform_local.workloads import SharedWorkloadLimiter, WorkloadPolicy
from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.operations_demo import FixtureRevision
from rehearsal.production_checks import check_nawa, cost_report
from rehearsal.quality_cycle import release, score
from test_enterprise_operations import POLICIES, WIRE, headers, identity
from test_operations_platform import configuration


class StagingTests(unittest.TestCase):
    @unittest.skipUnless(find_spec("cryptography"), "Requires enterprise signing dependencies.")
    def test_signed_bundle_pins_workers_and_requires_shared_state(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

        conf = configuration(workloads=POLICIES, metrics_reader_only=True, category_minima={"citation": "0.90"})
        for revision in conf.revisions:
            revision.origin = f"https://model-{revision.name}.example"
            revision.upstream_token_env = "GPU_MODEL_TOKEN"
        raw = (conf.model_dump_json(indent=2) + "\n").encode()
        signer = Ed25519PrivateKey.generate()
        signature = b64encode(signer.sign(raw)).decode()
        with tempfile.TemporaryDirectory() as folder:
            pub = Path(folder) / "catalog.pem"
            pub.write_bytes(signer.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo))
            first = conf.revisions[0]
            image = "registry.example/gateway@sha256:" + "b" * 64
            target = {"image": "registry.example/vllm@" + first.runtime_digest, "model_pvc": "weights",
                      "tls_secret": "serving-tls", "auth_secret": "serving-token", "manifest_configmap": "manifest"}
            manifest = render(raw, signature, pub, namespace="staging", image=image,
                              origin="https://inference.example", targets={first.name: target})
            self.assertIn(json.dumps(raw.decode()), manifest)
            self.assertIn(first.runtime_digest, manifest)
            self.assertIn(first.model_digest, manifest)
            self.assertIn("PLATFORM_REQUIRE_SHARED_STATE", manifest)
            self.assertIn("topologySpreadConstraints", manifest)
            self.assertIn("inference-quality", manifest)
            cron, = (json.loads(doc) for doc in manifest.split("\n---\n")
                     if '"kind": "CronJob"' in doc and '"name": "inference-quality"' in doc)
            args = cron["spec"]["jobTemplate"]["spec"]["template"]["spec"]["containers"][0]["args"]
            self.assertEqual(args[args.index("--minimum-citation") + 1], "0.90")
            self.assertNotIn("managed-inference-state", manifest)
            with self.assertRaises(ValueError):
                verify_catalog(raw + b" ", pub, signature)
            with self.assertRaises(ValueError):
                render(raw, signature, pub, namespace="staging", image=image, origin="https://inference.example",
                       targets={first.name: {**target, "image": image}})

    def test_shared_quota_limits_parallel_admission_and_recovers_expired_lease(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.sqlite"
            store = ReleaseStore(path, "stable", {"stable": "a"})
            peer = ReleaseStore(path, "stable", {"stable": "a"})
            tick = 100.0
            store.clock = peer.clock = lambda _: tick
            policy = WorkloadPolicy.model_validate(POLICIES[0])
            first, second = [SharedWorkloadLimiter([policy], item, 10) for item in (store, peer)]
            with ThreadPoolExecutor() as threads:
                admitted = list(threads.map(lambda row: row[0].acquire_shared(policy, row[1]),
                                            ((first, "a"), (second, "b"))))
            self.assertCountEqual([result[0] for result in admitted], [None, "workload_concurrency_exceeded"])
            self.assertEqual(second.summary()[0]["inflight"], 1)
            tick += 26
            self.assertEqual(second.summary()[0]["inflight"], 0)
            self.assertEqual(second.acquire_shared(policy, "c")[0], "workload_rate_exceeded")
            tick += 36
            self.assertEqual(second.acquire_shared(policy, "d"), (None, 0))
            first.finish_shared("d")
            self.assertEqual(second.summary()[0]["admitted_last_minute"], 1)
            self.assertEqual(second.summary()[0]["inflight"], 0)

    def test_cost_and_quality_preserve_measured_boundaries(self):
        raw = json.dumps({"currency": "AED", "window_start": "2026-01-01T00:00:00Z",
                          "window_end": "2026-01-02T00:00:00Z",
                          "workloads": [{"name": "nawa", "actual_charge": "2.50", "successful_requests": 250}]}).encode()
        report = cost_report(raw, Decimal("2"))
        self.assertTrue(report["budget_exceeded"])
        self.assertEqual(Decimal(report["workloads"][0]["per_1000_successes"]), 10)
        request = {"http_status": 200, "request_id": "test", "serving_revision": "stable", "exact_match": True}
        result = score({"dataset_sha256": "test", "requests": [
            {"language": "en", **request}, {"language": "ar", **request, "serving_revision": "candidate"},
        ]}, {"en": 1.0, "ar": 1.0})
        self.assertFalse(result["passed"])
        mixed = score({"dataset_sha256": "test", "requests": [
            {"language": "en", **request}, {"language": "ar", **request, "serving_revision": "candidate"},
        ]}, {"en": 1.0, "ar": 1.0}, allow_mixed=True)
        self.assertTrue(mixed["passed"])
        self.assertEqual(mixed["by_revision"]["candidate"]["ar"]["matched"], 1)

    def test_scheduled_quality_uses_task_floors_for_each_sampled_revision(self):
        rows = [
            {"http_status": 200, "request_id": "test", "serving_revision": revision,
             "language": language, "category": category,
             "exact_match": not (revision == "candidate" and language == "ar" and category == "citation")}
            for revision in ("stable", "candidate")
            for language in ("en", "ar")
            for category in ("citation", "extraction")
        ]
        report = {"dataset_sha256": "test", "requests": rows}
        overall = {"en": 1.0, "ar": 0.5}
        self.assertTrue(score(report, overall, allow_mixed=True)["passed"])
        decision = score(report, overall, allow_mixed=True, category_minima={"citation": Decimal("0.5")})
        self.assertTrue(decision["by_category"]["citation"]["ar"]["passed"])
        self.assertFalse(decision["categories_by_revision"]["candidate"]["citation"]["ar"]["passed"])
        self.assertFalse(decision["passed"])


class WorkflowTests(unittest.IsolatedAsyncioTestCase):
    def fixture(self, database, dsn=None, quota=60, **options):
        return build_managed_gateway(
            configuration(workloads=[{**POLICIES[0], "requests_per_minute": quota}], **options), database,
            identity, backend_factory=lambda spec: FixtureRevision("stable"), shared_dsn=dsn,
        )

    async def test_canary_automatically_reverts_failed_serving_probe(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.fixture(Path(folder) / "state.sqlite")
            backend = httpx.ASGITransport(app=app)

            async def mismatch_after_promotion(request):
                response = await backend.handle_async_request(request)
                if response.headers.get("X-Model-Revision") == "candidate":
                    await response.aclose()
                    return httpx.Response(503, json={})
                return response

            async with (
                httpx.AsyncClient(base_url="http://fixture", headers=headers("ops"), transport=backend) as ops,
                httpx.AsyncClient(base_url="http://fixture", headers=headers("nawa"),
                                  transport=httpx.MockTransport(mismatch_after_promotion)) as workload,
            ):
                report = await release(ops, workload, "candidate", {"en": 1.0, "ar": 1.0})
                self.assertTrue(report["rolled_back"])
                self.assertEqual((await ops.get("/internal/releases")).json()["active"], "stable")
                audit = (await ops.get("/internal/releases/history")).json()["events"]
                self.assertEqual([event["action"] for event in audit], ["validate", "promote", "rollback"])

    async def test_nawa_fixture_contract_retains_correlation_ids(self):
        async def reply(request):
            data = json.loads(request.content)
            return httpx.Response(200, json={"result": "46", "inference_request_id": "trace-" + data["language"],
                                             "model_revision": "stable"})
        async with httpx.AsyncClient(base_url="https://nawa.example", transport=httpx.MockTransport(reply)) as client:
            data = await check_nawa(client, "/inference-check", [
                {"id": lang, "language": lang, "document": "synthetic payload", "expected": "46"}
                for lang in ("en", "ar")
            ])
        self.assertTrue(data["passed"])
        self.assertNotIn("synthetic payload", json.dumps(data))

    async def test_nawa_correlation_requires_matching_gateway_revision(self):
        _, _, corpus = load_dataset(DATASETS["bilingual-holdout-v1"])
        cases = [{"id": row["id"], "language": row["language"], "document": row["prompt"],
                  "expected": row["expected"]} for row in corpus
                 if row["id"] in {"holdout-source-01-en", "holdout-source-01-ar"}]
        with tempfile.TemporaryDirectory() as folder:
            backend = httpx.ASGITransport(app=self.fixture(Path(folder) / "state.sqlite"))
            async with (
                httpx.AsyncClient(base_url="http://fixture", headers=headers("nawa"), transport=backend) as workload,
                httpx.AsyncClient(base_url="http://fixture", headers=headers("ops"), transport=backend) as gateway,
            ):
                async def adapter(request):
                    payload = json.loads(request.content)
                    response = (await workload.post("/v1/chat/completions", json={
                        "model": "local-test", "messages": [{"role": "user", "content": payload["document"]}],
                        "max_tokens": 16,
                    })).raise_for_status()
                    revision = response.headers["X-Model-Revision"]
                    return httpx.Response(200, json={
                        "result": response.json()["result"],
                        "inference_request_id": response.headers["X-Request-ID"],
                        "model_revision": "candidate" if request.url.params.get("mismatch") else revision,
                    })

                async with httpx.AsyncClient(base_url="http://nawa-fixture",
                                             transport=httpx.MockTransport(adapter)) as client:
                    accepted = await check_nawa(client, "/inference-check", cases, gateway)
                    rejected = await check_nawa(client, "/inference-check?mismatch=1", cases, gateway)
                    self.assertTrue(accepted["passed"])
                    self.assertEqual([case["gateway_correlated"] for case in accepted["cases"]], [True, True])
                    self.assertFalse(rejected["passed"])
                    self.assertTrue(rejected["gateway_correlation_required"])
                    self.assertEqual([case["gateway_correlated"] for case in rejected["cases"]], [False, False])

    @unittest.skipUnless(os.getenv("PLATFORM_TEST_POSTGRES_DSN"), "Requires isolated PostgreSQL service.")
    async def test_shared_postgres_routes_release_and_quota_across_two_apps(self):
        dsn = os.environ["PLATFORM_TEST_POSTGRES_DSN"]
        first, second = [await asyncio.to_thread(
            self.fixture, None, dsn, 5, canary={"max_percent": 25, "minimum_samples": 5},
        ) for _ in range(2)]
        async with (
            httpx.AsyncClient(base_url="http://first", transport=httpx.ASGITransport(app=first)) as client,
            httpx.AsyncClient(base_url="http://second", transport=httpx.ASGITransport(app=second)) as peer,
        ):
            ops = headers("ops")
            validated = await client.post("/internal/releases/validate", json={"revision": "candidate"},
                                          headers={**ops, "X-Release-Generation": "0"})
            validated.raise_for_status()
            split = await peer.post("/internal/releases/canary", json={"revision": "candidate", "percent": 5},
                                    headers={**ops, "X-Release-Generation": "1"})
            split.raise_for_status()
            # A restarted replica must retain the persisted canary's backend configuration.
            store = first.state.release_store
            saved = await asyncio.to_thread(store.status)
            reduced = {name: value for name, value in store.revisions.items() if name != "candidate"}
            with self.assertRaisesRegex(ValueError, "Keep the canary revision configured"):
                await asyncio.to_thread(PostgresReleaseStore, dsn, "stable", {**reduced, "restart-unused": "fixture"})
            self.assertEqual(await asyncio.to_thread(store.status), saved)
            with closing(store.connect()) as db:
                self.assertIsNone(db.execute("SELECT name FROM revisions WHERE name = ?", ("restart-unused",)).fetchone())
            reopened = await asyncio.to_thread(PostgresReleaseStore, dsn, "stable", store.revisions)
            self.assertEqual(await asyncio.to_thread(reopened.status), saved)
            with patch("platform_local.managed_gateway.canary_bucket", return_value=0):
                for worker in (client, peer, client, peer, client):
                    routed = await worker.post("/v1/chat/completions", json=WIRE, headers=headers("nawa"))
                    routed.raise_for_status()
                    self.assertEqual(routed.headers["X-Model-Revision"], "candidate")
            promoted = await peer.post("/internal/releases/promote", json={"revision": "candidate"},
                                       headers={**ops, "X-Release-Generation": "2"})
            promoted.raise_for_status()
            summary = (await peer.get("/internal/operations/workloads", headers=ops)).raise_for_status().json()
            self.assertEqual(summary["workloads"][0]["admitted_last_minute"], 5)
            self.assertEqual(summary["workloads"][0]["observed_requests"], 5)
            limited = await peer.post("/v1/chat/completions", json=WIRE, headers=headers("nawa"))
            self.assertEqual(limited.status_code, 429)
            self.assertEqual(limited.json()["error"]["category"], "workload_rate_exceeded")
            events = (await peer.get("/internal/releases/history", headers=ops)).raise_for_status().json()["events"]
            self.assertEqual([item["action"] for item in events], ["validate", "canary_set", "promote"])
            self.assertEqual(events[-1]["detail"]["canary_evidence"]["samples"], 5)
            # An unsuccessful revalidation must revoke approval across replicas.
            approved = await client.post("/internal/releases/validate", json={"revision": "stable"},
                                         headers={**ops, "X-Release-Generation": "3"})
            approved.raise_for_status()
            with patch("platform_local.managed_gateway.evaluate", side_effect=RuntimeError("synthetic private detail")):
                failed = await peer.post("/internal/releases/validate", json={"revision": "stable"},
                                         headers={**ops, "X-Release-Generation": "4"})
            self.assertEqual(failed.status_code, 422)
            self.assertNotIn("private detail", failed.text)
            observed = first.state.release_store.status()
            self.assertEqual(observed["generation"], 6)
            self.assertEqual(observed["active"], "candidate")
            self.assertIsNone(observed["approval"])
            blocked = await client.post("/internal/releases/promote", json={"revision": "stable"},
                                        headers={**ops, "X-Release-Generation": "6"})
            self.assertEqual(blocked.status_code, 409)
            approved = await client.post("/internal/releases/validate", json={"revision": "stable"},
                                         headers={**ops, "X-Release-Generation": "6"})
            approved.raise_for_status()
            entered = asyncio.Event()
            async def waiting_evaluator(*args, **kwargs):
                entered.set()
                await asyncio.Event().wait()
            with patch("platform_local.managed_gateway.evaluate", side_effect=waiting_evaluator):
                pending = asyncio.create_task(peer.post(
                    "/internal/releases/validate", json={"revision": "stable"},
                    headers={**ops, "X-Release-Generation": "7"}))
                try:
                    await asyncio.wait_for(entered.wait(), 3)
                    in_progress = first.state.release_store.status()
                    self.assertEqual(in_progress["generation"], 8)
                    self.assertIsNone(in_progress["approval"])
                    refused = await client.post("/internal/releases/promote", json={"revision": "stable"},
                                                headers={**ops, "X-Release-Generation": "8"})
                    self.assertEqual(refused.status_code, 409)
                    pending.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await pending
                finally:
                    pending.cancel()
                    await asyncio.gather(pending, return_exceptions=True)
            observed = first.state.release_store.status()
            self.assertEqual(observed["generation"], 9)
            self.assertIsNone(observed["approval"])
            self.assertEqual(observed["active"], "candidate")
            last = first.state.release_store.recent_history(1)[0]
            self.assertEqual(last["detail"]["reason"], "validation_cancelled")
