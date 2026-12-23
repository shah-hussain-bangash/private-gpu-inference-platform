"""Mocked profile/monitor coordination only; no GPU, model or load requests."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from platform_local.gpu_query import GpuQueryCleanupError
from platform_local.session import capture, gpu_row


OPTIONS = dict(label='fixture',revision='a'*40,model_revision='fixture',runtime_revision='fixture',
               requests=4,concurrency=2,warmup=1)


class TelemetryProfileBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.monitor_failed = asyncio.Event()
        self.query_calls = 0
        self.failure = GpuQueryCleanupError()

    async def query(self):
        self.query_calls += 1
        if self.query_calls == 1:
            return gpu_row('Synthetic GPU, 1.0, 100, 10, 20')
        self.monitor_failed.set()
        raise self.failure

    def client(self):
        return httpx.AsyncClient(base_url='http://fixture',transport=httpx.MockTransport(
            lambda _: httpx.Response(200,json={'status':'upstream-healthy'})))

    async def test_profile_failure_is_not_replaced_by_monitor_failure(self):
        primary = ValueError('synthetic benchmark failure')
        async def fail(*args,**kwargs):
            await self.monitor_failed.wait()
            raise primary
        with patch('platform_local.session.run',new=AsyncMock(side_effect=fail)) as run:
            async with self.client() as client:
                with self.assertRaises(ValueError) as caught:
                    await asyncio.wait_for(capture(client,**OPTIONS,gpu_query=self.query),3)
        self.assertIs(caught.exception,primary)
        self.assertEqual(run.await_count,1)

    async def test_no_later_profile_starts_after_fatal_monitor_failure(self):
        async def complete(*args,**kwargs):
            await self.monitor_failed.wait()
            return {'outcomes':{'completed':4},'fixture':'NO LOAD REQUESTS'}
        with patch('platform_local.session.run',new=AsyncMock(side_effect=complete)) as run:
            async with self.client() as client:
                with self.assertRaises(GpuQueryCleanupError) as caught:
                    await asyncio.wait_for(capture(client,**OPTIONS,gpu_query=self.query),3)
        self.assertIs(caught.exception,self.failure)
        self.assertEqual(run.await_count,1)
        self.assertEqual(self.query_calls,2)  # No post-profile query after fatal failure.

    async def test_caller_cancellation_is_not_replaced_by_failed_monitor(self):
        started = asyncio.Event()
        async def wait(*args,**kwargs):
            started.set()
            await asyncio.Event().wait()
        with patch('platform_local.session.run',new=AsyncMock(side_effect=wait)):
            async with self.client() as client:
                task = asyncio.create_task(capture(client,**OPTIONS,gpu_query=self.query))
                try:
                    await asyncio.wait_for(started.wait(),1)
                    await asyncio.wait_for(self.monitor_failed.wait(),2)
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                finally:
                    if not task.done():
                        task.cancel()
                        try:
                            await task
                        except asyncio.CancelledError:
                            pass

    async def test_fresh_caller_cancellation_during_cleanup_takes_precedence(self):
        entered, failed, cancelled = asyncio.Event(), asyncio.Event(), asyncio.Event()
        calls = []
        async def query():
            calls.append(1)
            if len(calls) == 1:
                return gpu_row('Synthetic GPU, 1.0, 100, 10, 20')
            entered.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                raise
        async def fail(*args,**kwargs):
            await entered.wait()
            failed.set()
            raise ValueError('synthetic benchmark failure')
        with patch('platform_local.session.run',new=AsyncMock(side_effect=fail)):
            async with self.client() as client:
                task = asyncio.create_task(capture(client,**OPTIONS,gpu_query=query))
                try:
                    await asyncio.wait_for(failed.wait(),2)
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                    self.assertTrue(cancelled.is_set())
                finally:
                    if not task.done():
                        task.cancel()
                        try:
                            await task
                        except asyncio.CancelledError:
                            pass
