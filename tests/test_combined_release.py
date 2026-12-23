"""Interaction fixtures for pinned PR35 + PR36; no external inference."""
import asyncio
import unittest

from platform_local.gateway import create_app
from test_gateway import HEADERS, PAYLOAD, TOKEN, client_for
from test_release import OPERATOR, OPERATOR_TOKEN, change


class TailCandidate:
    def __init__(self):
        self.mode = "pass"
        self.language = "ar"
        self.entered = asyncio.Event()
        self.proceed = asyncio.Event()
        self.calls = []
        self.closed = []

    async def __call__(self, request):
        language = "en" if request.messages[0].content.isascii() else "ar"
        self.calls.append(language)
        try:
            yield "synthetic prefix"
            if self.mode != "pass" and language == self.language:
                self.entered.set()
                await self.proceed.wait()
                if self.mode == "error":
                    raise RuntimeError("synthetic tail failure")
            yield " tail"
        finally:
            self.closed.append(language)


class CombinedReleaseTests(unittest.IsolatedAsyncioTestCase):
    async def state(self, client):
        return (await client.get("/internal/releases", headers=OPERATOR)).json()

    async def assert_stable_and_idle(self, client, candidate):
        self.assertEqual(candidate.calls, candidate.closed)
        self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 0)
        response = await client.post("/v1/chat/completions", headers=HEADERS, json=PAYLOAD)
        self.assertEqual(response.headers["X-Model-Revision"], "local-stable")

    async def assert_fresh_lifecycle(self, client, candidate, generation):
        candidate.mode = "pass"
        checked = await change(client, "validate", generation)
        self.assertEqual(checked.json()["candidate_check"], "passed")
        self.assertEqual(checked.json()["generation"], generation + 1)
        self.assertEqual((await change(client, "promote", generation)).status_code, 409)
        promoted = await change(client, "promote", generation + 1)
        self.assertEqual(promoted.json()["active_revision"], "local-candidate")
        rolled = await change(client, "rollback", generation + 2)
        self.assertEqual(rolled.json()["active_revision"], "local-stable")
        self.assertEqual(rolled.json()["candidate_check"], "pending")

    async def test_arabic_tail_failure_cannot_reuse_approval_or_dispatch_a_second_probe(self):
        candidate = TailCandidate()
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate)
        async with client_for(app) as client:
            self.assertEqual((await change(client, "validate", 0)).json()["candidate_check"], "passed")
            candidate.mode = "error"
            pending = asyncio.create_task(change(client, "validate", 1))
            try:
                await asyncio.wait_for(candidate.entered.wait(), 2)
                self.assertEqual(candidate.calls, ["en", "ar", "en", "ar"])
                self.assertEqual((await self.state(client))["candidate_check"], "pending")
                self.assertEqual((await change(client, "promote", 1)).status_code, 409)
                duplicate = await change(client, "validate", 1)
                self.assertEqual(duplicate.status_code, 409)
                self.assertEqual(duplicate.json()["error"]["category"], "candidate_validation_in_progress")
                self.assertEqual(len(candidate.calls), 4)
                response = await client.post("/v1/chat/completions", headers=HEADERS, json=PAYLOAD)
                self.assertEqual(response.headers["X-Model-Revision"], "local-stable")
                self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 1)
                candidate.proceed.set()
                checked = await asyncio.wait_for(pending, 2)
                self.assertEqual(checked.json()["candidate_check"], "failed")
                self.assertEqual(checked.json()["generation"], 2)
            finally:
                if not pending.done():
                    pending.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await pending
            self.assertEqual((await change(client, "promote", 2)).status_code, 409)
            await self.assert_stable_and_idle(client, candidate)
            await self.assert_fresh_lifecycle(client, candidate, 2)

    async def test_cancellation_after_english_prefix_closes_source_and_keeps_approval_pending(self):
        candidate = TailCandidate()
        candidate.language = "en"
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate)
        async with client_for(app) as client:
            await change(client, "validate", 0)
            candidate.mode = "stall"
            pending = asyncio.create_task(change(client, "validate", 1))
            try:
                await asyncio.wait_for(candidate.entered.wait(), 2)
            finally:
                pending.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await pending
            self.assertEqual(await self.state(client), {
                "active_revision": "local-stable", "generation": 1, "candidate_check": "pending",
            })
            self.assertEqual(candidate.calls, ["en", "ar", "en"])
            self.assertEqual((await change(client, "promote", 1)).status_code, 409)
            await self.assert_stable_and_idle(client, candidate)
            await self.assert_fresh_lifecycle(client, candidate, 1)

    async def test_timeout_after_arabic_prefix_fails_and_allows_a_new_full_validation(self):
        candidate = TailCandidate()
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate, timeout_seconds=.1)
        async with client_for(app) as client:
            await change(client, "validate", 0)
            candidate.mode = "stall"
            checked = await asyncio.wait_for(change(client, "validate", 1), 2)
            self.assertTrue(candidate.entered.is_set())
            self.assertEqual(checked.json()["candidate_check"], "failed")
            self.assertEqual(checked.json()["generation"], 2)
            self.assertEqual(candidate.calls, ["en", "ar", "en", "ar"])
            self.assertEqual((await change(client, "promote", 2)).status_code, 409)
            await self.assert_stable_and_idle(client, candidate)
            await self.assert_fresh_lifecycle(client, candidate, 2)
