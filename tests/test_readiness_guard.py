"""Disposable gateway/CPU readiness failures only; no existing service or model."""

import asyncio
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock

import httpx

from platform_local.managed_gateway import build_managed_gateway
from rehearsal.operations_demo import FixtureRevision
from test_enterprise_operations import headers, identity
from test_operations_platform import configuration


class ReadinessGuardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        self.stable=FixtureRevision('stable');self.candidate=FixtureRevision('stable')
        self.app=build_managed_gateway(
            configuration(canary={'max_percent':25,'minimum_samples':5},monitoring_interval_seconds=2),
            Path(folder.name)/'fixture.sqlite',identity,
            backend_factory=lambda spec:self.candidate if spec.name=='candidate' else self.stable)
        self.client=httpx.AsyncClient(base_url='http://fixture',transport=httpx.ASGITransport(app=self.app))
        self.addAsyncCleanup(self.client.aclose)

    async def start(self,generation):
        for action,number,extra in (('validate',generation,{}),('canary',generation+1,{'percent':5})):
            response=await self.client.post('/internal/releases/'+action,
                headers={**headers('ops'),'X-Release-Generation':str(number)},
                json={'revision':'candidate',**extra})
            response.raise_for_status()

    async def stopped(self):
        async with asyncio.timeout(3):
            while self.app.state.release_store.status()['canary']:
                await asyncio.sleep(0.02)
        event=self.app.state.release_store.recent_history(1)[0]
        self.assertEqual((event['actor'],event['detail']['reason']),('system:canary-guard','candidate_unready'))
        self.assertEqual(self.app.state.release_store.status()['active'],'stable')
        self.assertIsNone(self.app.state.release_store.status()['approval'])

    async def test_probe_exception_stops_canary_and_guard_protects_next_rollout(self):
        await self.start(0);original=self.candidate.ready
        self.candidate.ready=AsyncMock(side_effect=RuntimeError('PRIVATE-readiness-detail'))
        with self.assertLogs('platform_local.managed_gateway',level='WARNING') as logs:
            async with self.app.router.lifespan_context(self.app):
                await self.stopped()
                self.candidate.ready=original
                await self.start(3)
                self.candidate.ready=AsyncMock(return_value=False)
                await self.stopped()
        self.assertIn('RuntimeError','\n'.join(logs.output))
        self.assertNotIn('PRIVATE','\n'.join(logs.output))
        self.assertEqual(self.app.state.release_store.status()['generation'],6)

    async def test_truthy_nonboolean_probe_cannot_keep_a_canary_healthy(self):
        await self.start(0)
        self.candidate.ready=AsyncMock(return_value={'ready':True,'detail':'PRIVATE-payload'})
        with self.assertLogs('platform_local.managed_gateway',level='WARNING') as logs:
            async with self.app.router.lifespan_context(self.app):
                await self.stopped()
        self.assertNotIn('PRIVATE','\n'.join(logs.output))
        self.assertIn('non-boolean','\n'.join(logs.output))

    async def test_active_probe_exception_returns_unready_without_exposing_details(self):
        original=self.stable.ready
        self.stable.ready=AsyncMock(side_effect=RuntimeError('PRIVATE-active-detail'))
        with self.assertLogs('platform_local.managed_gateway',level='WARNING') as logs:
            response=await self.client.get('/readyz')
        self.assertEqual(response.status_code,503)
        self.assertNotIn('PRIVATE',response.text+'\n'.join(logs.output))
        self.assertEqual((await self.client.get('/healthz')).status_code,200)
        self.stable.ready=original
        self.assertEqual((await self.client.get('/readyz')).status_code,200)

    async def test_cancellation_propagates_and_finishes_owned_probe(self):
        entered=asyncio.Event();finished=asyncio.Event()
        async def waiting():
            try:
                entered.set();await asyncio.Event().wait()
            finally:
                finished.set()
        self.stable.ready=waiting
        with self.assertNoLogs('platform_local.managed_gateway',level='WARNING'):
            task=asyncio.create_task(self.client.get('/readyz'))
            try:
                await asyncio.wait_for(entered.wait(),1)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError): await task
                await asyncio.wait_for(finished.wait(),1)
            finally:
                if not task.done(): task.cancel()
                await asyncio.gather(task,return_exceptions=True)

    async def test_existing_transport_and_timeout_failures_remain_unready(self):
        for error in (TimeoutError('PRIVATE-timeout'),httpx.ConnectError('PRIVATE-connect')):
            self.stable.ready=AsyncMock(side_effect=error)
            with self.subTest(error=type(error).__name__),self.assertNoLogs('platform_local.managed_gateway',level='WARNING'):
                response=await self.client.get('/readyz')
            self.assertEqual(response.status_code,503)
            self.assertNotIn('PRIVATE',response.text)


if __name__ == '__main__':
    unittest.main()
