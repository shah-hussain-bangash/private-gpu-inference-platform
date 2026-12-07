"""Prior approval must be unavailable on peers before revalidation starts."""

import asyncio
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration, OPS_HEADERS


class RevalidationStartTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_invalidation_never_calls_evaluator(self):
        with tempfile.TemporaryDirectory() as folder:
            app = build_managed_gateway(configuration(), Path(folder)/'state.sqlite',
                                        LocalIdentity('app-test', 'operator-test'),
                                        backend_factory=lambda spec: FixtureRevision(spec.name))
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                                         base_url='http://fixture') as client:
                async def validate(generation):
                    return await client.post('/internal/releases/validate', json={'revision':'candidate'},
                        headers={**OPS_HEADERS, 'X-Release-Generation':str(generation)})
                (await validate(0)).raise_for_status()
                with (
                    patch.object(app.state.release_store, 'begin_validation', side_effect=sqlite3.OperationalError('fixture')),
                    patch('platform_local.managed_gateway.evaluate', new=AsyncMock()) as evaluator,
                ):
                    self.assertEqual((await validate(1)).status_code, 503)
                evaluator.assert_not_called()
                self.assertEqual(app.state.release_store.status()['generation'], 1)
                self.assertIsNotNone(app.state.release_store.status()['approval'])

    async def test_peer_cannot_promote_old_approval_while_evaluator_is_running(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'state.sqlite'
            def gateway():
                return build_managed_gateway(configuration(), path, LocalIdentity('app-test', 'operator-test'),
                                             backend_factory=lambda spec: FixtureRevision(spec.name))
            first, second = gateway(), gateway()
            async with (
                httpx.AsyncClient(transport=httpx.ASGITransport(app=first), base_url='http://first') as client,
                httpx.AsyncClient(transport=httpx.ASGITransport(app=second), base_url='http://second') as peer,
            ):
                async def release(worker, action, generation):
                    return await worker.post('/internal/releases/'+action, json={'revision':'candidate'},
                        headers={**OPS_HEADERS, 'X-Release-Generation':str(generation)})
                (await release(client, 'validate', 0)).raise_for_status()
                entered, proceed = asyncio.Event(), asyncio.Event()
                from platform_local.managed_gateway import evaluate
                async def waiting(*args, **kwargs):
                    entered.set()
                    await proceed.wait()
                    return await evaluate(*args, **kwargs)
                with patch('platform_local.managed_gateway.evaluate', side_effect=waiting):
                    pending = asyncio.create_task(release(client, 'validate', 1))
                    try:
                        await asyncio.wait_for(entered.wait(), 3)
                        self.assertEqual((await release(peer, 'promote', 1)).status_code, 409)
                        state = second.state.release_store.status()
                        self.assertIsNone(state['approval'])
                        self.assertEqual(state['generation'], 2)
                        self.assertEqual((await release(peer, 'promote', 2)).status_code, 409)
                        proceed.set()
                        completed = await pending
                        completed.raise_for_status()
                        self.assertEqual(completed.json()['state']['generation'], 3)
                    finally:
                        proceed.set()
                        if not pending.done():
                            pending.cancel()
                        await asyncio.gather(pending, return_exceptions=True)
                (await release(peer, 'promote', 3)).raise_for_status()
