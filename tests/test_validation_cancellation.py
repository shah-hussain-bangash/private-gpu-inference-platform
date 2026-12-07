"""Synthetic request cancellation, durable cleanup and competing release decisions."""

import asyncio
from contextlib import asynccontextmanager, suppress
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

import httpx

from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration, OPS_HEADERS


class ValidationCancellationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/'state.sqlite'
        self.app = self.gateway()
        self.store = self.app.state.release_store
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url='http://fixture')
        self.addAsyncCleanup(self.client.aclose)
        (await self.release('validate', 0)).raise_for_status()

    def gateway(self):
        return build_managed_gateway(configuration(), self.path, LocalIdentity('app-test', 'operator-test'),
                                     backend_factory=lambda spec: FixtureRevision(spec.name))

    async def release(self, action, generation):
        return await self.client.post('/internal/releases/'+action, json={'revision':'candidate'},
            headers={**OPS_HEADERS, 'X-Release-Generation':str(generation)})

    @asynccontextmanager
    async def evaluating(self):
        entered = asyncio.Event()
        async def blocked(*args, **kwargs):
            entered.set()
            await asyncio.Event().wait()
        with patch('platform_local.managed_gateway.evaluate', side_effect=blocked):
            task = asyncio.create_task(self.release('validate', 1))
            try:
                await asyncio.wait_for(entered.wait(), 3)
                yield task
            finally:
                if not task.done():
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task

    async def test_cancellation_revokes_prior_approval_and_remains_cancelled(self):
        async with self.evaluating() as task:
            task.cancel('fixture private cancellation detail')
            with self.assertRaises(asyncio.CancelledError):
                await task
        reopened = self.gateway().state.release_store
        state = reopened.status()
        self.assertEqual(state['generation'], 3)
        self.assertEqual(state['active'], 'stable')
        self.assertIsNone(state['approval'])
        events = reopened.history(0, 10)
        self.assertEqual([event['action'] for event in events], ['validate','validate_start','validate'])
        self.assertEqual(events[-1]['detail']['reason'], 'validation_cancelled')
        self.assertFalse(events[-1]['detail']['passed'])
        self.assertNotIn('private cancellation detail', json.dumps(events))
        for generation in (1, 3):
            self.assertEqual((await self.release('promote', generation)).status_code, 409)
        (await self.release('validate', 3)).raise_for_status()
        (await self.release('promote', 4)).raise_for_status()

    async def test_second_cancellation_waits_for_the_same_single_write(self):
        entered, proceed = threading.Event(), threading.Event()
        original = self.store.record_validation
        def delayed(*args, **kwargs):
            entered.set()
            if not proceed.wait(3):
                raise TimeoutError('synthetic write barrier timed out')
            return original(*args, **kwargs)
        async with self.evaluating() as task:
            with patch.object(self.store, 'record_validation', side_effect=delayed) as record:
                try:
                    task.cancel()
                    self.assertTrue(await asyncio.to_thread(entered.wait, 2))
                    task.cancel()
                    await asyncio.sleep(0)
                    self.assertFalse(task.done())
                finally:
                    proceed.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertEqual(record.call_count, 1)
        self.assertIsNone(self.store.status()['approval'])
        self.assertEqual(len(self.store.history(0, 10)), 3)

    async def test_cancelled_stale_attempt_cannot_overwrite_peer_approval(self):
        async with self.evaluating() as task:
            peer = self.gateway().state.release_store
            original = peer.history(0, 10)[0]['detail']
            approval = original | {'validated_by':'new-peer-validator'}
            peer.record_validation(2, actor='new-peer-validator', detail=approval)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        state = self.store.status()
        self.assertEqual(state['generation'], 3)
        self.assertEqual(state['approval']['validated_by'], 'new-peer-validator')
        self.assertEqual(len(self.store.history(0, 10)), 3)

    async def test_failed_cancellation_record_preserves_start_revocation(self):
        async with self.evaluating() as task:
            with patch.object(self.store, 'record_validation', side_effect=sqlite3.OperationalError('private database detail')), \
                 self.assertLogs('platform_local.managed_gateway', level='WARNING') as logs:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
        self.assertIn('OperationalError', '\n'.join(logs.output))
        self.assertNotIn('private database detail', '\n'.join(logs.output))
        self.assertEqual(self.store.status()['generation'], 2)
        self.assertIsNone(self.store.status()['approval'])
        events = self.store.history(0, 10)
        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]['action'], 'validate_start')
