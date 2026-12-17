"""Injected failures and synthetic metadata only; no model, GPU or serving processes."""

import asyncio
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import io
import json
import subprocess
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from rehearsal.workstation_serving import main, run, write_report
from platform_local.gpu_query import GpuQueryCleanupError


class ServingRetentionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.args = SimpleNamespace(vllm_executable='/fixture/vllm',model_dir='/fixture/model',
            work_dir=self.temp.name,output=Path(self.temp.name)/'report.json')
        self.runtime = SimpleNamespace(start=AsyncMock(),stop=AsyncMock(),origin='http://127.0.0.1:1')
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        values = dict(OwnedVllm=self.runtime,source_fingerprint='b'*64,artifact_manifest=[])
        self.mock = {key:self.stack.enter_context(patch('rehearsal.workstation_serving.'+key,return_value=value))
            for key,value in values.items()}
        self.queries = self.stack.enter_context(patch('rehearsal.workstation_serving.subprocess.check_output',
            side_effect=['','a'*40,'FIXTURE GPU','FIXTURE vLLM']))

    async def execute(self):
        with redirect_stdout(io.StringIO()):
            return await run(self.args)

    def retained(self):
        raw = self.args.output.read_text(encoding='utf-8')
        self.assertNotIn('PRIVATE',raw)
        return json.loads(raw)

    def pipeline(self, *, gateway_cleanup=None):
        async def server(stack,*args,**kwargs):
            if gateway_cleanup is not None:
                stack.push_async_callback(gateway_cleanup)
            return SimpleNamespace(returncode=None),('127.0.0.1',1)
        self.mock['start_server'] = self.stack.enter_context(patch(
            'rehearsal.workstation_serving.start_server',side_effect=server))
        self.stack.enter_context(patch('rehearsal.workstation_serving.socket.create_server',return_value=object()))
        context = self.stack.enter_context(patch('rehearsal.workstation_serving.httpx.AsyncClient'))
        context.return_value.__aenter__.return_value = SimpleNamespace(get=AsyncMock(return_value=httpx.Response(200)))
        self.mock['gpu_inventory'] = self.stack.enter_context(patch(
            'rehearsal.workstation_serving.query_gpu_uuid',new=AsyncMock(return_value=
                'GPU-00000000-0000-0000-0000-000000000000')))
        self.mock['read_gpu'] = self.stack.enter_context(patch('rehearsal.workstation_serving.read_gpu',
            return_value={'memory_used_mib':1,'utilization_pct':1}))
        self.mock['evaluate'] = self.stack.enter_context(patch('rehearsal.workstation_serving.evaluate',
            return_value={'cases':[],'by_language':{},'fixture':'NO QUALITY SAMPLES'}))
        async def profile(*args,**kwargs):
            await asyncio.sleep(0)
            return {'outcomes':{},'completion_ms':{},'fixture':'NO LOAD REQUESTS'}
        self.mock['profile'] = self.stack.enter_context(patch('rehearsal.workstation_serving.profile',side_effect=profile))
        async def observe(*args,on_checkpoint,**kwargs):
            on_checkpoint('baseline_inference_completed')
            on_checkpoint('upstream_unready')
            return {'status':'recovered','recovery_probe_exact_match':True,
                'observed_unready_to_success_seconds':.1,'fixture':'FABRICATED; NOT RECOVERY TIMING'}
        self.mock['observe'] = self.stack.enter_context(patch('rehearsal.workstation_serving.observe_recovery',side_effect=observe))

    async def test_startup_error_is_retained_even_when_cleanup_fails(self):
        self.runtime.start.side_effect = ValueError('PRIVATE startup path')
        self.runtime.stop.side_effect = RuntimeError('PRIVATE cleanup token')
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure'],{'type':'ValueError','step':'model-startup'})
        self.assertEqual(report['finalization_failures'],{'runtime_stop':{'type':'RuntimeError'}})
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['runs'],[])
        self.assertEqual(report['profiles'],[])
        self.assertEqual(report['recovery_trials'],[])

    async def test_poststart_inventory_timeout_retains_failure_and_stops_owned_worker(self):
        self.pipeline()
        self.mock['gpu_inventory'].side_effect = subprocess.TimeoutExpired(
            ['PRIVATE inventory command'],15,output='PRIVATE output',stderr='PRIVATE error')
        with self.assertRaises(subprocess.TimeoutExpired):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure'], {'type':'TimeoutExpired','step':'gpu-inventory'})
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['runs'],[])
        self.assertEqual(report['profiles'],[])
        self.assertEqual(report['recovery_trials'],[])
        self.runtime.start.assert_awaited_once()
        self.runtime.stop.assert_awaited_once()
        self.mock['start_server'].assert_not_called()
        self.mock['evaluate'].assert_not_called()
        self.mock['profile'].assert_not_called()

    async def test_prestart_checkpoint_precedes_hardware_runtime_and_completed_fixture_has_separate_status(self):
        self.pipeline()
        def construct(*_):
            checkpoint = self.retained()
            self.assertEqual(checkpoint['report_stage'],'pre-start')
            self.assertEqual(checkpoint['measurement_status'],'not-started')
            self.assertEqual(checkpoint['runs'],[])
            return self.runtime
        self.mock['OwnedVllm'].side_effect = construct
        report = await self.execute()
        self.assertEqual(report,self.retained())
        self.assertEqual(report['execution_status'],'completed')
        self.assertEqual(report['measurement_status'],'completed')
        self.assertEqual(report['finalization_status'],'completed')
        self.assertEqual(report['finalization_failures'],{})
        self.assertNotIn('active_measurement',report)
        self.assertEqual((len(report['runs']),len(report['profiles']),len(report['recovery_trials'])),(6,4,2))

    async def test_partial_quality_survives_gateway_cleanup_failure(self):
        self.pipeline(gateway_cleanup=AsyncMock(side_effect=RuntimeError('PRIVATE gateway cleanup')))
        self.mock['evaluate'].side_effect = [{'cases':[],'by_language':{}},ValueError('PRIVATE quality')]
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertEqual(len(report['runs']),1)
        self.assertEqual(report['failure'],{'type':'ValueError','step':'quality-evaluation'})
        self.assertEqual(report['finalization_failures'],{'gateway-cleanup':{'type':'RuntimeError'}})
        self.assertEqual(report['active_measurement']['stage'],'quality')

    async def test_partial_load_and_samples_survive_later_profile_failure(self):
        self.pipeline()
        self.mock['profile'].side_effect = [{'outcomes':{},'completion_ms':{}},ValueError('PRIVATE profile')]
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertEqual((len(report['runs']),len(report['profiles']),len(report['recovery_trials'])),(6,1,0))
        self.assertEqual(report['failure']['step'],'load-profile')
        self.assertEqual(report['active_measurement']['stage'],'load')
        self.assertIn('gpu_profile_samples',report)
        self.assertEqual(report['finalization_failures'],{})  # No duplicate cleanup claim for propagated body error.

    async def test_fatal_monitor_prevents_later_profiles_and_preserves_completed_profile(self):
        self.pipeline()
        failed = asyncio.Event()
        calls = []
        async def query(*args,**kwargs):
            calls.append(1)
            if len(calls) == 1:
                return {'memory_used_mib':1,'utilization_pct':1}
            failed.set()
            raise GpuQueryCleanupError()
        async def profile(*args,**kwargs):
            await failed.wait()
            return {'outcomes':{},'completion_ms':{},'fixture':'NO LOAD REQUESTS'}
        self.mock['read_gpu'].side_effect = query
        self.mock['profile'].side_effect = profile
        with self.assertRaises(GpuQueryCleanupError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure'],{'type':'GpuQueryCleanupError','step':'gpu-monitor'})
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(len(report['profiles']),1)
        self.assertEqual(len(report['runs']),6)
        self.assertEqual(report['recovery_trials'],[])
        self.assertEqual(report['finalization_failures'],{})
        self.mock['profile'].assert_awaited_once()
        self.mock['observe'].assert_not_called()
        self.runtime.stop.assert_awaited_once()

    async def test_monitor_error_cannot_mask_load_error(self):
        self.pipeline()
        self.mock['read_gpu'].side_effect = [{'memory_used_mib':1,'utilization_pct':1},RuntimeError('PRIVATE monitor')]
        async def fail(*args,**kwargs):
            await asyncio.sleep(0)
            raise ValueError('PRIVATE load')
        self.mock['profile'].side_effect = fail
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure']['step'],'load-profile')
        self.assertEqual(report['finalization_failures'],{'gpu_monitor_cleanup':{'type':'RuntimeError'}})

    async def test_observer_cleanup_error_cannot_mask_baseline_timeout(self):
        self.pipeline()
        self.mock['observe'].side_effect = RuntimeError('PRIVATE observer')
        real_wait_for = asyncio.wait_for
        async def wait_for(awaitable,timeout):
            if timeout == 45:
                await asyncio.sleep(0)  # Let the observer actually fail before simulating timeout.
                awaitable.close()
                raise TimeoutError('PRIVATE baseline timeout')
            return await real_wait_for(awaitable,timeout)
        with patch('rehearsal.workstation_serving.asyncio.wait_for',side_effect=wait_for):
            with self.assertRaises(TimeoutError):
                await self.execute()
        report = self.retained()
        self.assertEqual(report['failure']['step'],'recovery-baseline')
        self.assertEqual(report['finalization_failures'],{'recovery_observer_cleanup':{'type':'RuntimeError'}})
        self.assertEqual(report['recovery_trials'],[])

    async def test_restart_cancellation_retains_previous_results(self):
        self.pipeline()
        self.runtime.start.side_effect = [None,asyncio.CancelledError('PRIVATE restart cancel')]
        with self.assertRaises(asyncio.CancelledError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['execution_status'],'cancelled')
        self.assertEqual(report['measurement_status'],'cancelled')
        self.assertEqual(report['failure']['step'],'recovery-restart')
        self.assertEqual((len(report['runs']),len(report['profiles']),len(report['recovery_trials'])),(6,4,0))

    async def test_gateway_cleanup_after_completed_measurements_marks_execution_failed(self):
        self.pipeline(gateway_cleanup=AsyncMock(side_effect=RuntimeError('PRIVATE cleanup')))
        with self.assertRaises(RuntimeError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['measurement_status'],'completed')
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['finalization_status'],'failed')
        self.assertEqual(len(report['recovery_trials']),2)

    async def test_failed_initial_save_blocks_metadata_runtime_and_preserves_previous_file(self):
        self.args.output.write_bytes(b'previous report')
        with patch('rehearsal.report_store.os.fsync',side_effect=OSError('PRIVATE full disk')):
            with self.assertRaises(OSError):
                await self.execute()
        self.assertEqual(self.args.output.read_bytes(),b'previous report')
        self.mock['OwnedVllm'].assert_not_called()
        self.mock['artifact_manifest'].assert_not_called()
        self.assertEqual(len(self.queries.call_args_list),2)
        self.assertEqual(list(Path(self.temp.name).iterdir()),[self.args.output])

    async def test_source_destination_refused_before_git_queries(self):
        self.args.output.write_bytes(b'protected source fixture')
        with patch('rehearsal.workstation_serving.SOURCE_ROOT',Path(self.temp.name)):
            with self.assertRaisesRegex(ValueError,'outside the source checkout'):
                await self.execute()
        self.assertEqual(self.args.output.read_bytes(),b'protected source fixture')
        self.queries.assert_not_called()
        self.mock['OwnedVllm'].assert_not_called()

    async def test_source_recheck_blocks_runtime_and_hardware(self):
        self.mock['source_fingerprint'].side_effect = ['b'*64,'c'*64,'c'*64]
        with self.assertRaises(ValueError):
            await self.execute()
        self.assertEqual(self.retained()['failure']['step'],'source-recheck')
        self.assertEqual(len(self.queries.call_args_list),2)
        self.mock['OwnedVllm'].assert_not_called()

    async def test_constructor_and_metadata_failure_are_retained(self):
        for stage in ('hardware-capture','runtime-construction'):
            self.queries.side_effect = ['','a'*40,'FIXTURE GPU','FIXTURE vLLM']
            if stage == 'hardware-capture':
                self.queries.side_effect = ['','a'*40,OSError('PRIVATE hardware')]
            else:
                self.mock['OwnedVllm'].side_effect = OSError('PRIVATE constructor')
            with self.assertRaises(OSError):
                await self.execute()
            self.assertEqual(self.retained()['failure']['step'],stage)
        self.runtime.stop.assert_not_called()

    async def test_fingerprint_failure_does_not_hide_primary_error(self):
        self.runtime.start.side_effect = ValueError('PRIVATE startup')
        self.mock['source_fingerprint'].side_effect = ['b'*64,'b'*64,RuntimeError('PRIVATE fingerprint')]
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertFalse(report['source_unchanged'])
        self.assertEqual(report['finalization_failures'],{'source_fingerprint':{'type':'RuntimeError'}})

    async def test_final_save_failure_preserves_checkpoint_and_exception_precedence(self):
        for primary in (ValueError('PRIVATE startup'),asyncio.CancelledError('PRIVATE cancel')):
            self.queries.side_effect = ['','a'*40,'FIXTURE GPU','FIXTURE vLLM']
            self.runtime.start.side_effect = primary
            checkpoints = []
            def preflight_then_fail(output,report):
                if checkpoints:
                    raise OSError('PRIVATE final save')
                write_report(output,report)
                checkpoints.append(output.read_bytes())
            with patch('rehearsal.workstation_serving.write_report',side_effect=preflight_then_fail):
                expected = asyncio.CancelledError if isinstance(primary,asyncio.CancelledError) else OSError
                with self.assertRaises(expected) as error:
                    await self.execute()
            self.assertIsInstance(error.exception.__cause__,OSError if expected is asyncio.CancelledError else ValueError)
            self.assertEqual(self.args.output.read_bytes(),checkpoints[0])
            self.assertEqual(json.loads(checkpoints[0])['report_stage'],'pre-start')

    async def test_failed_later_checkpoints_preserve_last_completed_cohort(self):
        self.pipeline()
        saved = []
        errors = [OSError('PRIVATE incremental save'),OSError('PRIVATE final save')]
        def save_then_fail(output,report):
            if len(saved) < 2:
                write_report(output,report)
                saved.append(output.read_bytes())
            else:
                raise errors.pop(0)
        with patch('rehearsal.workstation_serving.write_report',side_effect=save_then_fail):
            with self.assertRaises(OSError) as error:
                await self.execute()
        self.assertIsInstance(error.exception.__cause__,OSError)
        self.assertEqual(self.args.output.read_bytes(),saved[-1])
        checkpoint = self.retained()
        self.assertEqual(checkpoint['report_stage'],'in-progress')
        self.assertEqual(checkpoint['execution_status'],'running')
        self.assertEqual(len(checkpoint['runs']),1)

    async def test_cleanup_cancellation_preserves_primary_record_and_propagates_cancel(self):
        self.runtime.start.side_effect = ValueError('PRIVATE startup')
        self.runtime.stop.side_effect = asyncio.CancelledError('PRIVATE cleanup cancel')
        with self.assertRaises(asyncio.CancelledError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure']['type'],'ValueError')
        self.assertEqual(report['execution_status'],'cancelled')
        self.assertEqual(report['finalization_failures'],{'runtime_stop':{'type':'CancelledError'}})

    async def test_caller_cancellation_during_observer_cleanup_is_not_swallowed(self):
        self.pipeline()
        cleanup_entered = asyncio.Event()
        async def observer(*args,**kwargs):
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cleanup_entered.set()
                await asyncio.Event().wait()
        self.mock['observe'].side_effect = observer
        real_wait_for = asyncio.wait_for
        async def wait_for(awaitable,timeout):
            if timeout == 45:
                await asyncio.sleep(0)
                awaitable.close()
                raise TimeoutError('PRIVATE baseline timeout')
            return await real_wait_for(awaitable,timeout)
        with patch('rehearsal.workstation_serving.asyncio.wait_for',side_effect=wait_for):
            attempt = asyncio.create_task(self.execute())
            try:
                await real_wait_for(cleanup_entered.wait(),1)
                attempt.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await attempt
            finally:
                if not attempt.done():
                    attempt.cancel()
                    try:
                        await attempt
                    except asyncio.CancelledError:
                        pass
        report = self.retained()
        self.assertEqual(report['failure'],{'type':'TimeoutError','step':'recovery-baseline'})
        self.assertEqual(report['execution_status'],'cancelled')
        self.assertEqual(report['finalization_failures'],{'recovery_observer_cleanup':{'type':'CancelledError'}})


class ServingCliTests(unittest.TestCase):
    def test_cli_failure_summaries_are_type_only_and_cancellation_is_130(self):
        argv = ['serving','--vllm-executable','fixture','--model-dir','fixture','--work-dir','fixture','--output','fixture']
        for injected,code in ((ValueError('PRIVATE credential'),2),(asyncio.CancelledError('PRIVATE cancel'),130)):
            stderr = io.StringIO()
            with patch('sys.argv',argv),patch('rehearsal.workstation_serving.run',new=lambda args:'fixture'), \
                 patch('rehearsal.workstation_serving.asyncio.run',side_effect=injected),redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as error:
                    main()
            self.assertEqual(error.exception.code,code)
            self.assertNotIn('PRIVATE',stderr.getvalue())
