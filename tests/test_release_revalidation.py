"""Owned ASGI fixtures for local approval invalidation; no model or external service."""
import asyncio
import unittest

from platform_local.gateway import create_app
from test_gateway import HEADERS, PAYLOAD, TOKEN, client_for
from test_release import OPERATOR, OPERATOR_TOKEN, change


class ControlledCandidate:
    def __init__(self):
        self.calls = 0
        self.closed = 0
        self.block_next = False
        self.invalid = False
        self.entered = asyncio.Event()
        self.proceed = asyncio.Event()

    async def __call__(self, _request):
        self.calls += 1
        block = self.block_next
        self.block_next = False
        try:
            if block:
                self.entered.set()
                await self.proceed.wait()
            yield " " if self.invalid else "candidate"
        finally:
            self.closed += 1


class RevalidationTests(unittest.IsolatedAsyncioTestCase):
    async def state(self, client):
        return (await client.get("/internal/releases", headers=OPERATOR)).json()

    async def cancel(self, task):
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

    async def test_revalidation_revokes_previous_approval_before_first_await(self):
        candidate = ControlledCandidate()
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate)
        async with client_for(app) as client:
            self.assertEqual((await change(client, "validate", 0)).json()["candidate_check"], "passed")
            candidate.block_next = True
            pending = asyncio.create_task(change(client, "validate", 1))
            try:
                await asyncio.wait_for(candidate.entered.wait(), 2)
                self.assertEqual(await self.state(client), {
                    "active_revision": "local-stable", "generation": 1, "candidate_check": "pending",
                })
                blocked = await change(client, "promote", 1)
                self.assertEqual(blocked.status_code, 409)
                self.assertEqual(blocked.json()["error"]["category"], "candidate_not_approved")
                stable = await client.post("/v1/chat/completions", json=PAYLOAD, headers=HEADERS)
                self.assertEqual(stable.headers["X-Model-Revision"], "local-stable")
                self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 1)
            finally:
                await self.cancel(pending)
            self.assertEqual(candidate.calls, candidate.closed)

    async def test_concurrent_validation_does_not_dispatch_or_change_owner_state(self):
        candidate = ControlledCandidate()
        candidate.block_next = True
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate, max_concurrent=3)
        async with client_for(app) as client:
            pending = asyncio.create_task(change(client, "validate", 0))
            try:
                await asyncio.wait_for(candidate.entered.wait(), 2)
                duplicate = await asyncio.wait_for(change(client, "validate", 0), 2)
                self.assertEqual(duplicate.status_code, 409)
                self.assertEqual(duplicate.json()["error"]["category"], "candidate_validation_in_progress")
                self.assertEqual(candidate.calls, 1)
                self.assertEqual((await self.state(client))["candidate_check"], "pending")
                candidate.proceed.set()
                result = await asyncio.wait_for(pending, 2)
                self.assertEqual(result.json()["generation"], 1)
                self.assertEqual(result.json()["candidate_check"], "passed")
                self.assertEqual(candidate.calls, 2)
                self.assertEqual(candidate.closed, 2)
            finally:
                if not pending.done():
                    await self.cancel(pending)

    async def test_cancelled_revalidation_cannot_reuse_old_approval_and_can_retry(self):
        candidate = ControlledCandidate()
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate)
        async with client_for(app) as client:
            await change(client, "validate", 0)
            candidate.block_next = True
            pending = asyncio.create_task(change(client, "validate", 1))
            try:
                await asyncio.wait_for(candidate.entered.wait(), 2)
            finally:
                await self.cancel(pending)
            self.assertEqual(await self.state(client), {
                "active_revision": "local-stable", "generation": 1, "candidate_check": "pending",
            })
            self.assertEqual(candidate.calls, candidate.closed)
            self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 0)
            self.assertEqual((await change(client, "promote", 1)).status_code, 409)
            # Cancellation keeps the generation but never preserves the approval.
            checked = await change(client, "validate", 1)
            self.assertEqual(checked.json()["candidate_check"], "passed")
            self.assertEqual(checked.json()["generation"], 2)
            self.assertEqual((await change(client, "promote", 1)).status_code, 409)
            self.assertEqual((await change(client, "promote", 2)).json()["active_revision"], "local-candidate")
            self.assertEqual((await change(client, "rollback", 3)).json()["candidate_check"], "pending")

    async def test_timeout_fails_revalidation_and_releases_validation_owner(self):
        candidate = ControlledCandidate()
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate, timeout_seconds=.1)
        async with client_for(app) as client:
            await change(client, "validate", 0)
            candidate.block_next = True
            result = await asyncio.wait_for(change(client, "validate", 1), 2)
            self.assertEqual(result.json()["candidate_check"], "failed")
            self.assertEqual(result.json()["generation"], 2)
            self.assertEqual(candidate.calls, candidate.closed)
            self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 0)
            self.assertEqual((await change(client, "promote", 2)).status_code, 409)
            self.assertEqual((await change(client, "validate", 2)).json()["candidate_check"], "passed")

    async def test_failed_revalidation_replaces_prior_approval(self):
        candidate = ControlledCandidate()
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=candidate)
        async with client_for(app) as client:
            await change(client, "validate", 0)
            candidate.invalid = True
            result = await change(client, "validate", 1)
            self.assertEqual(result.json()["candidate_check"], "failed")
            self.assertEqual(result.json()["generation"], 2)
            self.assertEqual((await change(client, "promote", 2)).status_code, 409)
            candidate.invalid = False
            self.assertEqual((await change(client, "validate", 2)).json()["candidate_check"], "passed")

    async def test_rejected_revalidation_does_not_revoke_approval_or_reserve_capacity(self):
        candidate = ControlledCandidate()
        entered, proceed = asyncio.Event(), asyncio.Event()
        async def stable(_request):
            entered.set()
            await proceed.wait()
            yield "stable"
        app = create_app(TOKEN, backend=stable, release_token=OPERATOR_TOKEN,
                         candidate_backend=candidate, max_concurrent=1)
        async with client_for(app) as client:
            await change(client, "validate", 0)
            snapshot = await self.state(client)
            self.assertEqual((await change(client, "validate", 1, HEADERS)).status_code, 401)
            self.assertEqual((await change(client, "validate", 0)).status_code, 409)
            active = asyncio.create_task(client.post("/v1/chat/completions", json=PAYLOAD, headers=HEADERS))
            try:
                await asyncio.wait_for(entered.wait(), 2)
                rejected = await change(client, "validate", 1)
                self.assertEqual(rejected.status_code, 429)
                self.assertEqual(await self.state(client), snapshot)
                self.assertEqual(candidate.calls, 2)
                self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 1)
            finally:
                proceed.set()
                await asyncio.wait_for(active, 2)
            self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 0)
            self.assertEqual((await change(client, "promote", 1)).json()["active_revision"], "local-candidate")
