import asyncio
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from platform_local.canary import canary_bucket
from platform_local.managed_gateway import build_managed_gateway
from rehearsal.operations_demo import FixtureRevision
from test_enterprise_operations import WIRE, headers, identity
from test_operations_platform import configuration


class CanaryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.fixture = FixtureRevision("stable")
        self.candidate = FixtureRevision("stable")
        self.app = build_managed_gateway(
            configuration(canary={"max_percent": 25, "minimum_samples": 5}, monitoring_interval_seconds=2),
            Path(folder.name) / "state.sqlite", identity,
            backend_factory=lambda spec: self.candidate if spec.name == "candidate" else self.fixture,
        )
        self.client = httpx.AsyncClient(base_url="http://test", transport=httpx.ASGITransport(app=self.app))
        self.addAsyncCleanup(self.client.aclose)

    async def release(self, action, generation, *, percent=None, method="POST", token="ops"):
        body = {"revision": "candidate"}
        if percent is not None:
            body["percent"] = percent
        return await self.client.request(
            method, "/internal/releases/" + action, headers={**headers(token), "X-Release-Generation": str(generation)},
            json=body if method == "POST" else None,
        )

    async def infer(self, bucket):
        with patch("platform_local.managed_gateway.canary_bucket", return_value=bucket):
            return await self.client.post("/v1/chat/completions", headers=headers("nawa"), json=WIRE)

    async def assert_stage(self, count):
        payload = (await self.client.get("/internal/operations/overview", headers=headers("ops"))).raise_for_status().json()
        self.assertEqual(payload["canary"]["evidence"]["samples"], count)

    async def test_canary_gates_increases_and_promotion_by_stage(self):
        self.assertEqual(canary_bucket("0" * 30 + "63"), 99)
        self.assertEqual((await self.release("canary", 0, percent=1, token="nawa")).status_code, 401)
        self.assertEqual((await self.release("canary", 0, percent=1)).status_code, 409)
        (await self.release("validate", 0)).raise_for_status()
        self.assertEqual((await self.release("promote", 1)).status_code, 409)
        self.assertEqual((await self.release("canary", 1, percent=6)).status_code, 409)
        started = (await self.release("canary", 1, percent=5)).raise_for_status().json()
        self.assertEqual(started["active"], "stable")
        self.assertEqual((await self.release("canary", 1, method="DELETE")).status_code, 409)
        self.assertEqual((await self.release("canary", 2, percent=10)).status_code, 409)
        self.assertEqual((await self.infer(5)).headers["X-Model-Revision"], "stable")
        for _ in range(5):
            self.assertEqual((await self.infer(4)).headers["X-Model-Revision"], "candidate")
        await self.assert_stage(5)
        stepped = (await self.release("canary", 2, percent=10)).raise_for_status().json()
        self.assertEqual(stepped["canary"]["expires_at"], started["canary"]["expires_at"])
        await self.assert_stage(0)
        self.assertEqual((await self.release("promote", 3)).status_code, 409)
        for _ in range(5):
            self.assertEqual((await self.infer(9)).headers["X-Model-Revision"], "candidate")
        promoted = (await self.release("promote", 3)).raise_for_status().json()
        self.assertEqual(promoted["active"], "candidate")
        self.assertEqual(promoted["previous"], "stable")
        self.assertIsNone(promoted["canary"])

    async def test_expired_or_stopped_canary_routes_to_stable(self):
        (await self.release("validate", 0)).raise_for_status()
        (await self.release("canary", 1, percent=5)).raise_for_status()
        with self.app.state.release_store.write() as db:
            db.execute("UPDATE release_canary SET expires_at = 0")
        self.assertEqual((await self.infer(0)).headers["X-Model-Revision"], "stable")
        stopped = (await self.release("canary", 2, method="DELETE")).raise_for_status().json()
        self.assertIsNone(stopped["approval"])
        self.assertIsNone(stopped["canary"])
        self.assertEqual((await self.release("promote", 3)).status_code, 409)

    async def test_guard_automatically_stops_an_unready_candidate(self):
        (await self.release("validate", 0)).raise_for_status()
        (await self.release("canary", 1, percent=5)).raise_for_status()
        self.candidate.unavailable = True
        async with self.app.router.lifespan_context(self.app):
            async with asyncio.timeout(3):
                while self.app.state.release_store.status()["canary"]:
                    await asyncio.sleep(0.02)
        self.assertEqual((await self.infer(0)).headers["X-Model-Revision"], "stable")
        record = self.app.state.release_store.recent_history(1)[0]
        self.assertEqual(record["actor"], "system:canary-guard")
        self.assertEqual(record["detail"]["reason"], "candidate_unready")

    async def test_guard_stops_after_repeated_candidate_failures(self):
        (await self.release("validate", 0)).raise_for_status()
        (await self.release("canary", 1, percent=5)).raise_for_status()

        self.candidate.unavailable = True
        for _ in range(3):
            self.assertEqual((await self.infer(0)).status_code, 502)
        self.candidate.unavailable = False

        async with self.app.router.lifespan_context(self.app):
            async with asyncio.timeout(3):
                while self.app.state.release_store.status()["canary"]:
                    await asyncio.sleep(0.02)
        last = self.app.state.release_store.recent_history(1)[0]["detail"]
        self.assertEqual(last["reason"], "quality_gate_failed")
        self.assertEqual(last["evidence"]["failed"], 3)
