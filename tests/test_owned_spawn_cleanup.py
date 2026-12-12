"""Two real disposable POSIX CPU fixtures; no model, gateway, GPU or service recovery."""

import asyncio
from contextlib import ExitStack
import os
import signal
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from rehearsal.quality_decision import load_contract
from rehearsal.workstation_runner import OwnedVllm


@unittest.skipUnless(os.name == 'posix','Owned process-group fixture requires POSIX/WSL.')
class CpuCreationCleanupTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, *, ignore_term=False):
        original_spawn = asyncio.create_subprocess_exec
        children = []
        created, release = asyncio.Event(),asyncio.Event()
        async def gated_spawn(*args,**kwargs):
            # Replace the model command with a bounded CPU sleeper in its own session.
            code = 'import signal,time,sys; from pathlib import Path; '
            if ignore_term:
                code += 'signal.signal(signal.SIGTERM,signal.SIG_IGN); '
            code += 'Path(sys.argv[1]).write_text("ready"); time.sleep(30)'
            child = await original_spawn(sys.executable,'-c',code,str(marker),
                stdout=kwargs['stdout'],stderr=kwargs['stderr'],start_new_session=True)
            children.append(child)
            async def ready():
                while not marker.exists():
                    await asyncio.sleep(.01)
            await asyncio.wait_for(ready(),3)
            created.set()
            await release.wait()
            return child
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory)/'cpu-handler-ready'
            runtime = OwnedVllm('/fixture/not-executed','/fixture/not-a-model',Path(directory),
                load_contract()[0]['settings'])
            attempt = None
            try:
                with ExitStack() as patches:
                    patches.enter_context(patch('rehearsal.workstation_runner.asyncio.create_subprocess_exec',side_effect=gated_spawn))
                    if ignore_term:
                        patches.enter_context(patch('rehearsal.workstation_runner.OWNED_TERM_WAIT_SECONDS',.05))
                        patches.enter_context(patch('rehearsal.workstation_runner.OWNED_KILL_WAIT_SECONDS',1))
                    attempt = asyncio.create_task(runtime.start())
                    await asyncio.wait_for(created.wait(),3)
                    child, = children
                    self.assertIsNone(child.returncode)
                    self.assertEqual(os.getpgid(child.pid),child.pid)  # Dedicated group belongs to this new child.
                    self.assertNotEqual(child.pid,os.getpid())
                    attempt.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await attempt
                    self.assertIsNotNone(runtime._spawn_task)
                    self.assertIsNone(runtime.process)
                    release.set()
                    await asyncio.wait_for(runtime.stop(),3)
                self.assertEqual(child.returncode,-(signal.SIGKILL if ignore_term else signal.SIGTERM))
                self.assertIsNone(runtime.process)
                self.assertIsNone(runtime._spawn_task)
                self.assertIsNone(runtime.log)
            finally:
                release.set()
                if attempt is not None and not attempt.done():
                    attempt.cancel()
                    try:
                        await attempt
                    except asyncio.CancelledError:
                        pass
                if runtime._spawn_task is not None:
                    try:
                        await asyncio.wait_for(asyncio.shield(runtime._spawn_task),3)
                    except (Exception,asyncio.CancelledError):
                        pass
                # Test-owned PID only; never enumerate or signal existing services.
                for child in children:
                    if child.returncode is None:
                        child.kill()
                    await asyncio.wait_for(child.wait(),3)
                if runtime.log is not None:
                    runtime.log.close()

    async def test_real_cpu_child_is_reaped_after_cancel_before_handle_delivery(self):
        await self.exercise()

    async def test_real_cpu_child_ignoring_term_is_reaped_after_escalation(self):
        await self.exercise(ignore_term=True)
