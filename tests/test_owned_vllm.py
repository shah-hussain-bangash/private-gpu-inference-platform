"""Mocked process ownership only; never spawn vLLM or signal a real process."""

import asyncio
from contextlib import ExitStack, redirect_stdout
import io
import signal
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from rehearsal.quality_decision import load_contract
from rehearsal.workstation_runner import OwnedVllm


class OwnedRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.runtime = OwnedVllm('/fixture/vllm','/fixture/model',self.root,load_contract()[0]['settings'])
        self.process = SimpleNamespace(pid=12345,returncode=None,wait=AsyncMock(return_value=0))
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.spawn = self.stack.enter_context(patch('rehearsal.workstation_runner.asyncio.create_subprocess_exec',
            new=AsyncMock(return_value=self.process)))
        self.signals = self.stack.enter_context(patch('rehearsal.workstation_runner.os.killpg'))
        self.client = SimpleNamespace(get=AsyncMock(return_value=httpx.Response(200,
            json={'data':[{'id':'private-rehearsal'}]})))
        context = self.stack.enter_context(patch('rehearsal.workstation_runner.httpx.AsyncClient'))
        context.return_value.__aenter__.return_value = self.client

    async def start(self):
        with redirect_stdout(io.StringIO()):
            await self.runtime.start()

    async def test_second_start_cannot_replace_owned_handle_or_log(self):
        await self.start()
        first_log = self.runtime.log
        try:
            with self.assertRaisesRegex(RuntimeError,'already owns|in progress'):
                await self.start()
            self.assertIs(self.runtime.process,self.process)
            self.assertIs(self.runtime.log,first_log)
            self.assertEqual(self.runtime.starts,1)
            self.spawn.assert_awaited_once()
        finally:
            await self.runtime.stop()
            first_log.close()
        self.assertTrue(first_log.closed)

    async def test_overlapping_start_and_stop_cannot_replace_pending_start(self):
        entered, release = asyncio.Event(),asyncio.Event()
        async def spawn(*args,**kwargs):
            entered.set()
            await release.wait()
            return self.process
        self.spawn.side_effect = spawn
        first = asyncio.create_task(self.start())
        try:
            await asyncio.wait_for(entered.wait(),1)
            first_log = self.runtime.log
            with self.assertRaises(RuntimeError):
                await self.runtime.start()
            with self.assertRaises(RuntimeError):
                await self.runtime.stop()
            self.signals.assert_not_called()
            self.assertIs(self.runtime.log,first_log)
            self.assertFalse(first_log.closed)
            release.set()
            await asyncio.wait_for(first,1)
            self.spawn.assert_awaited_once()
        finally:
            release.set()
            await first
            await self.runtime.stop()

    async def test_overlapping_stop_and_start_cannot_change_owned_process(self):
        await self.start()
        entered, release = asyncio.Event(),asyncio.Event()
        async def wait():
            entered.set()
            await release.wait()
            return 0
        self.process.wait.side_effect = wait
        stopped = asyncio.create_task(self.runtime.stop())
        try:
            await asyncio.wait_for(entered.wait(),1)
            with self.assertRaises(RuntimeError):
                await self.runtime.stop()
            with self.assertRaises(RuntimeError):
                await self.runtime.start()
            self.assertIs(self.runtime.process,self.process)
            self.signals.assert_called_once()
        finally:
            release.set()
            await asyncio.wait_for(stopped,1)
        self.assertIsNone(self.runtime.process)
        self.assertIsNone(self.runtime.log)

    async def test_spawn_failure_requires_cleanup_before_retry(self):
        self.spawn.side_effect = OSError('fixture spawn error')
        with self.assertRaises(OSError):
            await self.start()
        first_log = self.runtime.log
        self.assertIsNone(self.runtime.process)
        with self.assertRaises(RuntimeError):
            await self.start()
        await self.runtime.stop()
        self.assertTrue(first_log.closed)
        self.signals.assert_not_called()
        self.spawn.side_effect = None
        await self.start()
        self.assertEqual(self.runtime.starts,2)
        await self.runtime.stop()

    async def test_existing_startup_log_is_preserved_without_spawning(self):
        log = self.root/'vllm-start-1.log'
        log.write_bytes(b'previous synthetic evidence')
        with self.assertRaises(FileExistsError):
            await self.start()
        self.assertEqual(log.read_bytes(),b'previous synthetic evidence')
        self.spawn.assert_not_called()
        self.assertIsNone(self.runtime.log)
        await self.runtime.stop()
        self.signals.assert_not_called()

    async def test_cancelled_readiness_requires_cleanup_then_restart_works(self):
        self.client.get.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await self.start()
        self.assertIs(self.runtime.process,self.process)
        with self.assertRaises(RuntimeError):
            await self.start()
        await self.runtime.stop()
        self.client.get.side_effect = None
        await self.start()
        self.assertEqual(self.runtime.starts,2)
        await self.runtime.stop()

    async def test_failed_stop_retains_handle_and_allows_cleanup_retry(self):
        await self.start()
        log = self.runtime.log
        self.signals.side_effect = OSError('fixture signal error')
        with self.assertRaises(OSError):
            await self.runtime.stop()
        self.assertIs(self.runtime.process,self.process)
        self.assertIs(self.runtime.log,log)
        with self.assertRaises(RuntimeError):
            await self.start()
        self.signals.side_effect = None
        await self.runtime.stop()
        self.assertTrue(log.closed)
        await self.runtime.stop()  # An already cleaned runtime remains safe to stop again.

    async def test_cancelled_creation_is_retained_until_cleanup_adopts_returned_handle(self):
        entered, release, cancelled = asyncio.Event(),asyncio.Event(),asyncio.Event()
        async def spawn(*args,**kwargs):
            entered.set()
            try:
                await release.wait()
            except asyncio.CancelledError:
                cancelled.set()
                raise
            return self.process
        self.spawn.side_effect = spawn
        attempt = asyncio.create_task(self.start())
        try:
            await asyncio.wait_for(entered.wait(),1)
            attempt.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await attempt
            self.assertFalse(cancelled.is_set(),'Caller cancellation must not discard pending process creation.')
            with self.assertRaises(RuntimeError):
                await self.runtime.start()
        finally:
            release.set()
            await self.runtime.stop()
        self.assertIsNone(self.runtime.process)
        self.assertIsNone(self.runtime.log)
        self.signals.assert_called_once()

    async def test_cancelled_cleanup_retains_creation_for_retry(self):
        entered, release = asyncio.Event(),asyncio.Event()
        async def spawn(*args,**kwargs):
            entered.set()
            await release.wait()
            return self.process
        self.spawn.side_effect = spawn
        attempt = asyncio.create_task(self.start())
        await asyncio.wait_for(entered.wait(),1)
        attempt.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await attempt
        creation = self.runtime._spawn_task
        cleanup = asyncio.create_task(self.runtime.stop())
        try:
            await asyncio.sleep(0)
            cleanup.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await cleanup
            self.assertIs(self.runtime._spawn_task,creation)
            self.assertFalse(creation.cancelled())
            self.assertFalse(self.runtime.log.closed)
            self.signals.assert_not_called()
        finally:
            release.set()
            await asyncio.wait_for(self.runtime.stop(),1)
        self.assertIsNone(self.runtime._spawn_task)

    async def test_factory_failure_after_caller_cancel_is_not_claimed_as_cleanup(self):
        entered, release = asyncio.Event(),asyncio.Event()
        async def spawn(*args,**kwargs):
            entered.set()
            await release.wait()
            raise OSError('fixture deferred factory failure')
        self.spawn.side_effect = spawn
        loop = asyncio.get_running_loop()
        prior_handler = loop.get_exception_handler()
        diagnostics = []
        loop.set_exception_handler(lambda loop,context:diagnostics.append(context))
        attempt = asyncio.create_task(self.start())
        await asyncio.wait_for(entered.wait(),1)
        attempt.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await attempt
        release.set()
        try:
            with self.assertRaises(OSError):
                await self.runtime.stop()
            self.assertIsNotNone(self.runtime._spawn_task)
            self.assertFalse(self.runtime.log.closed)
            self.signals.assert_not_called()
            with self.assertRaises(RuntimeError):
                await self.runtime.start()
            await asyncio.sleep(0)
            self.assertEqual(diagnostics,[],'Late factory errors must be observed, not logged by a cancelled shield.')
        finally:
            self.runtime.log.close()  # Test-only disposal; no child handle was fabricated.
            loop.set_exception_handler(prior_handler)

    async def test_cancel_after_factory_return_still_adopts_completed_task(self):
        attempt = None
        async def spawn(*args,**kwargs):
            attempt.cancel()
            return self.process
        self.spawn.side_effect = spawn
        attempt = asyncio.create_task(self.start())
        with self.assertRaises(asyncio.CancelledError):
            await attempt
        self.assertTrue(self.runtime._spawn_task.done())
        await self.runtime.stop()
        self.signals.assert_called_once()
        self.assertIsNone(self.runtime._spawn_task)

    async def test_unconfirmed_exit_after_forced_kill_retains_handle_for_retry(self):
        await self.start()
        log = self.runtime.log
        deadlines = []
        async def timed_out(awaitable,timeout):
            deadlines.append(timeout)
            awaitable.close()
            raise TimeoutError('fixture unconfirmed exit')
        try:
            with patch('rehearsal.workstation_runner.asyncio.wait_for',side_effect=timed_out):
                with self.assertRaises(TimeoutError):
                    await self.runtime.stop()
            self.assertEqual(deadlines,[30,10])
            self.assertIs(self.runtime.process,self.process)
            self.assertIs(self.runtime.log,log)
            self.assertFalse(log.closed)
            self.assertEqual([call.args[1] for call in self.signals.call_args_list],
                [signal.SIGTERM,signal.SIGKILL])
            with self.assertRaises(RuntimeError):
                await self.runtime.start()
        finally:
            await self.runtime.stop()

    async def test_forced_kill_waits_for_confirmed_exit_with_separate_deadline(self):
        await self.start()
        log = self.runtime.log
        deadlines = []
        async def wait(awaitable,timeout):
            deadlines.append(timeout)
            awaitable.close()
            if len(deadlines) == 1:
                raise TimeoutError('fixture term wait')
            return 0
        with patch('rehearsal.workstation_runner.asyncio.wait_for',side_effect=wait):
            await self.runtime.stop()
        self.assertEqual(deadlines,[30,10])
        self.assertEqual([call.args[1] for call in self.signals.call_args_list],
            [signal.SIGTERM,signal.SIGKILL])
        self.assertIsNone(self.runtime.process)
        self.assertTrue(log.closed)

    async def test_group_disappearance_during_escalation_still_requires_wait(self):
        await self.start()
        deadlines = []
        async def wait(awaitable,timeout):
            deadlines.append(timeout)
            awaitable.close()
            if len(deadlines) == 1:
                raise TimeoutError('fixture term wait')
            return 0
        self.signals.side_effect = [None,ProcessLookupError('fixture group disappeared')]
        with patch('rehearsal.workstation_runner.asyncio.wait_for',side_effect=wait):
            await self.runtime.stop()
        self.assertEqual(deadlines,[30,10])
        self.assertIsNone(self.runtime.process)
        self.assertIsNone(self.runtime.log)
