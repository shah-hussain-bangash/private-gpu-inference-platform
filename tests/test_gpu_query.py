"""Owned query lifecycle: mocks and disposable CPU children only, never a GPU."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

from platform_local.gpu_query import GpuQueryCleanupError, pending_query_count, retry_pending_cleanup
from platform_local.session import read_gpu


UUID = 'GPU-00000000-0000-0000-0000-000000000000'
ROW = b'Synthetic GPU, 1.0, 100, 10, 20\n'


class GpuQueryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.assertEqual(pending_query_count(),0)
        self.events, self.children = [], []
        self.enterContext(patch('platform_local.gpu_query.GPU_QUERY_TIMEOUT_SECONDS',2))
        self.enterContext(patch('platform_local.gpu_query.GPU_QUERY_CLEANUP_SECONDS',1))

    def event(self, ready=False):
        event = asyncio.Event()
        if ready:
            event.set()
        self.events.append(event)
        return event

    async def asyncTearDown(self):
        for event in self.events:
            event.set()
        try:
            with patch('platform_local.gpu_query.GPU_QUERY_CLEANUP_SECONDS',1):
                await retry_pending_cleanup()
        finally:
            for child in self.children:
                if child.returncode is None:
                    child.kill()  # Only a child created by this test is eligible.
                    await asyncio.wait_for(child.wait(),1)
        self.assertEqual(pending_query_count(),0)

    def process(self, *, waiting=False, exit_gate=None, finish_on_communication=True, missing=False):
        release = self.event(not waiting)
        exited = exit_gate or self.event(True)
        started = self.event()
        process = SimpleNamespace(returncode=None, started=started)
        state = {'killed':False}

        async def communicate():
            started.set()
            await release.wait()
            if finish_on_communication and not state['killed']:
                process.returncode = 0
            return ROW, b''

        def kill():
            if missing:
                raise ProcessLookupError()
            state['killed'] = True
            release.set()

        async def wait():
            await exited.wait()
            process.returncode = -9 if state['killed'] else 0
            return process.returncode

        process.communicate = AsyncMock(side_effect=communicate)
        process.kill = Mock(side_effect=kill)
        process.wait = AsyncMock(side_effect=wait)
        return process

    async def test_normal_query_parses_and_confirms_exit(self):
        process = self.process()
        with patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(return_value=process)) as spawn:
            result = await read_gpu('/fixture/not-executed',UUID)
        self.assertEqual(result['memory_used_mib'],10)
        self.assertEqual(spawn.call_args.kwargs['stderr'],asyncio.subprocess.DEVNULL)
        process.kill.assert_not_called()
        process.wait.assert_awaited_once()
        self.assertEqual(pending_query_count(),0)

    async def test_query_timeout_kills_and_confirms_owned_helper(self):
        process = self.process(waiting=True)
        with patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(return_value=process)):
            with self.assertRaisesRegex(ValueError,'timed out'):
                await read_gpu('/fixture/not-executed',UUID)
        process.kill.assert_called_once()
        process.wait.assert_awaited_once()
        self.assertEqual(pending_query_count(),0)

    async def test_unconfirmed_exit_blocks_replacement_until_explicit_retry(self):
        exited = self.event()
        process, replacement = self.process(waiting=True,exit_gate=exited), self.process()
        with patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(side_effect=[process,replacement])) as spawn:
            with self.assertRaises(GpuQueryCleanupError):
                await read_gpu('/fixture/not-executed',UUID)
            self.assertEqual(pending_query_count(),1)
            with self.assertRaises(GpuQueryCleanupError):
                await read_gpu('/fixture/not-executed',UUID)
            self.assertEqual(spawn.await_count,1)
            kills = process.kill.call_count
            with self.assertRaises(GpuQueryCleanupError):
                await asyncio.to_thread(lambda: asyncio.run(retry_pending_cleanup()))
            self.assertEqual(process.kill.call_count,kills)
            exited.set()
            await retry_pending_cleanup()
            self.assertEqual(pending_query_count(),0)
            self.assertEqual((await read_gpu('/fixture/not-executed',UUID))['memory_used_mib'],10)
            self.assertEqual(spawn.await_count,2)

    async def test_cancellation_during_communication_preserves_cancellation(self):
        process = self.process(waiting=True)
        with patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(return_value=process)):
            task = asyncio.create_task(read_gpu('/fixture/not-executed',UUID))
            await asyncio.wait_for(process.started.wait(),1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        process.kill.assert_called_once()
        process.wait.assert_awaited_once()
        self.assertEqual(pending_query_count(),0)

    async def test_cancelled_creation_retains_and_adopts_late_handle(self):
        created, release = self.event(), self.event()
        process = self.process(waiting=True)
        async def factory(*args,**kwargs):
            created.set()
            await release.wait()
            return process
        with patch('platform_local.gpu_query.GPU_QUERY_TIMEOUT_SECONDS',2), \
             patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(side_effect=factory)):
            task = asyncio.create_task(read_gpu('/fixture/not-executed',UUID))
            await asyncio.wait_for(created.wait(),1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(pending_query_count(),1)
            process.kill.assert_not_called()
            release.set()
            await retry_pending_cleanup()
        process.kill.assert_called_once()
        self.assertEqual(pending_query_count(),0)

    async def test_late_factory_error_is_consumed_without_background_payload(self):
        created, release, diagnostics = self.event(), self.event(), []
        loop = asyncio.get_running_loop()
        handler = loop.get_exception_handler()
        loop.set_exception_handler(lambda _loop,context: diagnostics.append(context))
        self.addCleanup(loop.set_exception_handler,handler)
        async def factory(*args,**kwargs):
            created.set()
            await release.wait()
            raise OSError('PRIVATE factory payload')
        with patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(side_effect=factory)):
            task = asyncio.create_task(read_gpu('/fixture/not-executed',UUID))
            await asyncio.wait_for(created.wait(),1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(pending_query_count(),1)
            release.set()
            await retry_pending_cleanup()
        self.assertEqual(diagnostics,[])
        self.assertEqual(pending_query_count(),0)

    async def test_disappearance_or_wait_error_does_not_confirm_cleanup(self):
        for scenario in ('disappearance','wait-error'):
            with self.subTest(scenario=scenario):
                exited = self.event()
                process = self.process(exit_gate=exited,finish_on_communication=False,missing=scenario=='disappearance')
                if scenario == 'wait-error':
                    original_wait, attempts = process.wait, []
                    async def wait():
                        attempts.append(1)
                        if len(attempts) == 1:
                            raise OSError('PRIVATE wait payload')
                        return await original_wait()
                    process.wait = AsyncMock(side_effect=wait)
                with patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(return_value=process)):
                    with self.assertRaises(GpuQueryCleanupError) as caught:
                        await read_gpu('/fixture/not-executed',UUID)
                    self.assertNotIn('PRIVATE',str(caught.exception))
                    self.assertEqual(pending_query_count(),1)
                    exited.set()
                    await retry_pending_cleanup()
                self.assertEqual(pending_query_count(),0)

    async def test_startup_error_is_sanitised_without_an_invented_handle(self):
        with patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(side_effect=OSError('PRIVATE path'))):
            with self.assertRaises(ValueError) as caught:
                await read_gpu('/fixture/not-executed',UUID)
        self.assertNotIn('PRIVATE',str(caught.exception))
        self.assertEqual(pending_query_count(),0)

    async def test_real_cpu_helper_timeout_confirms_direct_child_exit(self):
        original_spawn = asyncio.create_subprocess_exec
        async def factory(*args,**kwargs):
            child = await original_spawn(sys.executable,'-S','-c','import time; time.sleep(30)',**kwargs)
            self.children.append(child)
            return child
        with patch('platform_local.gpu_query.GPU_QUERY_TIMEOUT_SECONDS',0.2), \
             patch('platform_local.gpu_query.GPU_QUERY_CLEANUP_SECONDS',1), \
             patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(side_effect=factory)):
            with self.assertRaisesRegex(ValueError,'timed out'):
                await asyncio.wait_for(read_gpu('/fixture/not-executed',UUID),3)
        self.assertEqual(len(self.children),1)
        self.assertIsNotNone(self.children[0].returncode)
        if sys.platform == 'linux':
            self.assertFalse(Path('/proc',str(self.children[0].pid)).exists())
        self.assertEqual(pending_query_count(),0)

    async def test_real_cpu_child_is_retained_when_factory_delivery_is_cancelled(self):
        original_spawn = asyncio.create_subprocess_exec
        created, release = self.event(), self.event()
        async def factory(*args,**kwargs):
            child = await original_spawn(sys.executable,'-S','-c','import time; time.sleep(30)',**kwargs)
            self.children.append(child)
            created.set()
            await release.wait()
            return child
        with patch('platform_local.gpu_query.GPU_QUERY_TIMEOUT_SECONDS',2), \
             patch('platform_local.gpu_query.asyncio.create_subprocess_exec',new=AsyncMock(side_effect=factory)):
            task = asyncio.create_task(read_gpu('/fixture/not-executed',UUID))
            await asyncio.wait_for(created.wait(),1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(pending_query_count(),1)
            self.assertIsNone(self.children[0].returncode)
            release.set()
            with patch('platform_local.gpu_query.GPU_QUERY_CLEANUP_SECONDS',1):
                await retry_pending_cleanup()
        self.assertIsNotNone(self.children[0].returncode)
        self.assertEqual(pending_query_count(),0)
