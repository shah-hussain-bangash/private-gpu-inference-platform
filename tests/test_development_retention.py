"""Failure injection and temporary files only; no GPU, inference or real approval."""

import asyncio
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.workstation_runner import development, main, write_report


class DevelopmentRetentionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.args = SimpleNamespace(variants=['task-routed'],
            datasets=['bilingual-v1','bilingual-workstation-challenge-v1'],
            output=Path(self.temp.name)/'report.json',vllm_executable='/fixture/vllm',
            model_dir='/fixture/model',work_dir=self.temp.name)
        self.runtime = SimpleNamespace(start=AsyncMock(),stop=AsyncMock(),origin='http://127.0.0.1:1')
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        values = dict(OwnedVllm=self.runtime,source_fingerprint='b'*64,artifact_manifest=[],
            VllmBackend=object(),create_app=object(),evaluate={'cases':[],'by_language':{}})
        self.mock = {key:self.stack.enter_context(patch('rehearsal.workstation_runner.'+key,return_value=value))
            for key,value in values.items()}
        self.queries = self.stack.enter_context(patch('rehearsal.workstation_runner.subprocess.check_output',
            side_effect=['a'*40,'FIXTURE NOT GPU']))

    async def execute(self):
        with redirect_stdout(io.StringIO()):
            return await development(self.args)

    def retained(self):
        raw = self.args.output.read_text(encoding='utf-8')
        self.assertNotIn('PRIVATE',raw)
        return json.loads(raw)

    async def test_startup_error_survives_cleanup_error_with_redacted_report(self):
        self.runtime.start.side_effect = ValueError('PRIVATE startup path')
        self.runtime.stop.side_effect = RuntimeError('PRIVATE cleanup token')
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure'],{'type':'ValueError','step':'model-startup'})
        self.assertEqual(report['finalization_failures'],{'runtime_stop':{'type':'RuntimeError'}})
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['runs'],[])

    async def test_checkpoint_precedes_runtime_and_success_has_distinct_phase_status(self):
        def construct(*_):
            checkpoint = self.retained()
            self.assertEqual(checkpoint['report_stage'],'pre-start')
            self.assertEqual(checkpoint['execution_status'],'running')
            self.assertEqual(checkpoint['evaluation_status'],'not-started')
            self.assertEqual(checkpoint['runs'],[])
            return self.runtime
        self.mock['OwnedVllm'].side_effect = construct
        report = await self.execute()
        self.assertEqual(report,self.retained())
        self.assertEqual(report['evaluation_status'],'completed')
        self.assertEqual(report['execution_status'],'completed')
        self.assertEqual(report['finalization_status'],'completed')
        self.assertNotIn('active_evaluation',report)
        self.assertEqual(len(report['runs']),2)

    async def test_constructor_failure_is_retained_without_cleanup_claim(self):
        self.mock['OwnedVllm'].side_effect = ValueError('PRIVATE constructor')
        with self.assertRaises(ValueError):
            await self.execute()
        self.assertEqual(self.retained()['failure']['step'],'runtime-construction')
        self.runtime.stop.assert_not_called()

    async def test_partial_completed_cohort_survives_later_error(self):
        self.mock['evaluate'].side_effect = [{'cases':[],'by_language':{}},ValueError('PRIVATE evaluation')]
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertEqual(len(report['runs']),1)
        self.assertEqual(report['active_evaluation'],
            {'dataset':'bilingual-workstation-challenge-v1','prompt_variant':'task-routed'})
        self.assertEqual(report['evaluation_status'],'failed')

    async def test_evaluation_cancellation_survives_cleanup_failure(self):
        self.mock['evaluate'].side_effect = asyncio.CancelledError('PRIVATE cancellation')
        self.runtime.stop.side_effect = OSError('PRIVATE cleanup')
        with self.assertRaises(asyncio.CancelledError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['execution_status'],'cancelled')
        self.assertEqual(report['evaluation_status'],'cancelled')
        self.assertEqual(report['failure']['type'],'CancelledError')
        self.assertEqual(report['finalization_status'],'failed')

    async def test_cleanup_failure_after_completed_evaluation_is_not_inference_failure(self):
        self.runtime.stop.side_effect = RuntimeError('PRIVATE cleanup')
        with self.assertRaises(RuntimeError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['evaluation_status'],'completed')
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['finalization_failures'],{'runtime_stop':{'type':'RuntimeError'}})
        self.assertNotIn('failure',report)

    async def test_secondary_fingerprint_failure_does_not_hide_primary_error(self):
        self.runtime.start.side_effect = ValueError('PRIVATE startup')
        self.mock['source_fingerprint'].side_effect = ['b'*64,'b'*64,RuntimeError('PRIVATE fingerprint')]
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertFalse(report['source_unchanged'])
        self.assertEqual(report['finalization_failures'],{'source_fingerprint':{'type':'RuntimeError'}})

    async def test_failed_first_save_blocks_hardware_runtime_and_preserves_old_file(self):
        self.args.output.write_bytes(b'old verified report')
        with patch('rehearsal.report_store.os.fsync',side_effect=OSError('PRIVATE full disk')):
            with self.assertRaises(OSError):
                await self.execute()
        self.assertEqual(self.args.output.read_bytes(),b'old verified report')
        self.mock['OwnedVllm'].assert_not_called()
        self.mock['artifact_manifest'].assert_not_called()
        self.assertEqual(len(self.queries.call_args_list),1)  # Git revision only; no hardware query.
        self.assertEqual(list(Path(self.temp.name).iterdir()),[self.args.output])

    async def test_late_save_failure_preserves_checkpoint_and_exception_precedence(self):
        for primary in (ValueError('PRIVATE startup'),asyncio.CancelledError('PRIVATE cancel')):
            with self.subTest(primary=type(primary).__name__):
                self.queries.side_effect = ['a'*40,'FIXTURE NOT GPU']
                self.runtime.start.side_effect = primary
                checkpoints = []
                def preflight_then_fail(output,report):
                    if checkpoints:
                        raise OSError('PRIVATE late save')
                    write_report(output,report)
                    checkpoints.append(output.read_bytes())
                with patch('rehearsal.workstation_runner.write_report',side_effect=preflight_then_fail):
                    expected = asyncio.CancelledError if isinstance(primary,asyncio.CancelledError) else OSError
                    with self.assertRaises(expected) as error:
                        await self.execute()
                cause = error.exception.__cause__
                self.assertIsInstance(cause,OSError if expected is asyncio.CancelledError else ValueError)
                self.assertEqual(self.args.output.read_bytes(),checkpoints[0])
                self.assertEqual(json.loads(checkpoints[0])['report_stage'],'pre-start')

    async def test_source_output_is_refused_without_overwriting_input(self):
        protected = Path(self.temp.name)/'frozen.json'
        protected.write_bytes(b'protected fixture input')
        self.args.output = protected
        with patch('rehearsal.workstation_runner.SOURCE_ROOT',Path(self.temp.name)):
            with self.assertRaisesRegex(ValueError,'outside the source checkout'):
                await self.execute()
        self.assertEqual(protected.read_bytes(),b'protected fixture input')
        self.mock['source_fingerprint'].assert_not_called()
        self.mock['OwnedVllm'].assert_not_called()
        self.queries.assert_not_called()

    async def test_source_drift_after_checkpoint_blocks_runtime(self):
        self.mock['source_fingerprint'].side_effect = ['b'*64,'c'*64,'c'*64]
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure']['step'],'source-recheck')
        self.assertFalse(report['source_unchanged'])
        self.mock['OwnedVllm'].assert_not_called()
        self.assertEqual(len(self.queries.call_args_list),1)

    async def test_hardware_failure_is_retained_without_runtime_construction(self):
        self.queries.side_effect = ['a'*40,OSError('PRIVATE hardware command')]
        with self.assertRaises(OSError):
            await self.execute()
        self.assertEqual(self.retained()['failure']['step'],'hardware-capture')
        self.mock['OwnedVllm'].assert_not_called()

    async def test_cleanup_cancellation_takes_precedence_without_losing_primary_record(self):
        self.runtime.start.side_effect = ValueError('PRIVATE startup')
        self.runtime.stop.side_effect = asyncio.CancelledError('PRIVATE cleanup cancellation')
        with self.assertRaises(asyncio.CancelledError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure']['type'],'ValueError')
        self.assertEqual(report['execution_status'],'cancelled')
        self.assertEqual(report['finalization_failures'],{'runtime_stop':{'type':'CancelledError'}})


class DevelopmentCliTests(unittest.TestCase):
    def test_errors_and_cancellation_use_bounded_summaries(self):
        argv = ['development','--vllm-executable','fixture','--model-dir','fixture',
            '--work-dir','fixture','--output','fixture']
        for injected,code in ((ValueError('PRIVATE credential'),2),(asyncio.CancelledError('PRIVATE cancel'),130)):
            stderr = io.StringIO()
            with patch('sys.argv',argv),patch('rehearsal.workstation_runner.development',new=lambda args:'fixture'), \
                 patch('rehearsal.workstation_runner.asyncio.run',side_effect=injected),redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as error:
                    main()
            self.assertEqual(error.exception.code,code)
            self.assertNotIn('PRIVATE',stderr.getvalue())
