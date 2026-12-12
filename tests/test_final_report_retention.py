"""Injected failures only: no model, GPU, network or real label approval."""

import asyncio
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.workstation_final import main, run, write_report


class FinalRetentionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.args = SimpleNamespace(vllm_executable='/fixture/vllm',model_dir='/fixture/model',
            work_dir=self.temp.name,output=Path(self.temp.name)/'report.json')
        self.runtime = SimpleNamespace(start=AsyncMock(),stop=AsyncMock(),origin='http://127.0.0.1:1')
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        values = dict(require_review={'status':'SYNTHETIC TEST ONLY'},
            OwnedVllm=self.runtime,source_fingerprint='b'*64,
            require_baseline_artifacts=([],{}),runtime_snapshot={'fixture':'not GPU'},
            require_baseline_runtime=None,artifact_manifest=[],create_app=object(),
            decision={'decision':'block'},evaluate={'cases':[],'by_language':{}},VllmBackend=object())
        self.mock = {name:self.stack.enter_context(patch('rehearsal.workstation_final.'+name,return_value=value))
                     for name,value in values.items()}
        self.source_queries = self.stack.enter_context(patch('rehearsal.workstation_final.subprocess.check_output',side_effect=['','a'*40]))

    async def execute(self):
        with redirect_stdout(io.StringIO()):
            return await run(self.args)

    def retained(self):
        content = self.args.output.read_text(encoding='utf-8')
        self.assertNotIn('PRIVATE',content)
        return json.loads(content)

    async def test_successful_fixture_finalization_retains_completed_but_blocked_report(self):
        report = await self.execute()
        self.assertEqual(report,self.retained())
        self.assertEqual(report['execution_status'],'completed')
        self.assertEqual(report['evaluation_status'],'completed')
        self.assertEqual(report['finalization_status'],'completed')
        self.assertEqual(report['finalization_failures'],{})
        from rehearsal.quality_decision import load_contract
        from rehearsal.workstation_provenance import final_provenance_gates
        self.assertTrue(final_provenance_gates(report, load_contract()[0])['execution_completed']['passed'])
        self.assertEqual(report['quality_decision']['decision'],'block')
        self.runtime.start.assert_awaited_once()
        self.runtime.stop.assert_awaited_once()

    async def test_all_source_queries_bind_to_runner_checkout(self):
        from rehearsal.workstation_final import SOURCE_ROOT
        await self.execute()
        self.assertEqual(len(self.source_queries.call_args_list),2)
        for call in self.source_queries.call_args_list:
            self.assertEqual(call.kwargs['cwd'],SOURCE_ROOT)
        self.assertEqual(len(self.mock['source_fingerprint'].call_args_list),3)
        for call in self.mock['source_fingerprint'].call_args_list:
            self.assertEqual(call.args,(SOURCE_ROOT,))

    async def test_blocked_checkpoint_exists_before_runtime_construction(self):
        def construct(*args):
            checkpoint = self.retained()
            self.assertEqual(checkpoint['report_stage'],'pre-start')
            self.assertEqual(checkpoint['execution_status'],'running')
            self.assertEqual(checkpoint['evaluation_status'],'not-started')
            self.assertEqual(checkpoint['runs'],[])
            self.assertEqual(checkpoint['quality_decision']['decision'],'block')
            return self.runtime
        self.mock['OwnedVllm'].side_effect = construct
        report = await self.execute()
        self.assertTrue(report['report_preflight']['passed'])
        self.assertEqual(report['report_stage'],'final-attempt')

    async def test_failed_checkpoint_flush_blocks_runtime_and_model_metadata_work(self):
        self.args.output.write_bytes(b'previous verified report')
        def full_disk(_):
            raise OSError('PRIVATE disk full')
        with patch('rehearsal.report_store.os.fsync',side_effect=full_disk):
            with self.assertRaises(OSError):
                await self.execute()
        self.mock['OwnedVllm'].assert_not_called()
        self.mock['require_baseline_artifacts'].assert_not_called()
        self.mock['runtime_snapshot'].assert_not_called()
        self.runtime.start.assert_not_called()
        self.assertEqual(self.args.output.read_bytes(),b'previous verified report')
        self.assertEqual(list(Path(self.temp.name).iterdir()),[self.args.output])

    async def test_source_change_after_checkpoint_blocks_runtime_construction(self):
        self.mock['source_fingerprint'].side_effect = ['b'*64,'c'*64,'c'*64]
        with self.assertRaisesRegex(ValueError,'Source changed'):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure']['step'],'source-recheck')
        self.assertFalse(report['source_unchanged'])
        self.assertEqual(report['quality_decision']['decision'],'block')
        self.mock['OwnedVllm'].assert_not_called()

    async def test_source_checkout_destination_is_refused_without_writing(self):
        checkout = Path(self.temp.name)/'source'
        checkout.mkdir()
        protected = checkout/'frozen.json'
        protected.write_bytes(b'protected fixture input')
        self.args.output = protected
        with patch('rehearsal.workstation_final.SOURCE_ROOT',checkout):
            with self.assertRaisesRegex(ValueError,'outside the source checkout'):
                await self.execute()
        self.assertEqual(protected.read_bytes(),b'protected fixture input')
        self.mock['source_fingerprint'].assert_not_called()
        self.mock['OwnedVllm'].assert_not_called()

    async def test_missing_output_parent_is_not_created_and_blocks_startup(self):
        parent = Path(self.temp.name)/'missing'
        self.args.output = parent/'report.json'
        with self.assertRaises(FileNotFoundError):
            await self.execute()
        self.assertFalse(parent.exists())
        self.mock['OwnedVllm'].assert_not_called()
        self.runtime.start.assert_not_called()

    async def test_primary_error_survives_cleanup_failure_and_is_redacted(self):
        self.mock['require_baseline_artifacts'].side_effect = ValueError('PRIVATE artifact path')
        self.runtime.stop.side_effect = RuntimeError('PRIVATE cleanup token')
        with self.assertRaisesRegex(ValueError,'PRIVATE artifact'):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure'],{'type':'ValueError','step':'artifact-preflight'})
        self.assertEqual(report['finalization_failures'],{'runtime_stop':{'type':'RuntimeError'}})
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['evaluation_status'],'not-started')
        self.assertEqual(report['quality_decision']['decision'],'block')
        self.runtime.start.assert_not_called()
        self.runtime.stop.assert_awaited_once()

    async def test_constructor_failure_is_retained_without_cleanup_claim(self):
        self.mock['OwnedVllm'].side_effect = ValueError('PRIVATE configuration')
        with self.assertRaises(ValueError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure']['step'],'runtime-construction')
        self.assertEqual(report['runs'],[])
        self.runtime.stop.assert_not_called()

    async def test_cleanup_cancellation_propagates_while_original_failure_is_retained(self):
        self.mock['require_baseline_artifacts'].side_effect = ValueError('PRIVATE original')
        self.runtime.stop.side_effect = asyncio.CancelledError('PRIVATE cancellation')
        with self.assertRaises(asyncio.CancelledError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['failure']['type'],'ValueError')
        self.assertEqual(report['execution_status'],'cancelled')
        self.assertEqual(report['finalization_failures']['runtime_stop']['type'],'CancelledError')

    async def test_cancelled_start_retains_block_and_propagates_cancellation(self):
        self.runtime.start.side_effect = asyncio.CancelledError('PRIVATE cancellation')
        self.runtime.stop.side_effect = RuntimeError('PRIVATE cleanup')
        with self.assertRaises(asyncio.CancelledError):
            await self.execute()
        report = self.retained()
        self.assertEqual(report['execution_status'],'cancelled')
        self.assertEqual(report['failure']['type'],'CancelledError')
        self.assertEqual(report['finalization_failures']['runtime_stop']['type'],'RuntimeError')
        self.assertEqual(report['quality_decision']['decision'],'block')

    async def test_partial_runs_survive_independent_finalization_and_decision_errors(self):
        measured = {'cases':[],'by_language':{}}
        self.mock['evaluate'].side_effect = [measured,measured,ValueError('PRIVATE evaluation')]
        self.mock['artifact_manifest'].side_effect = OSError('PRIVATE after-files')
        self.mock['runtime_snapshot'].side_effect = [{'fixture':'not GPU'},TypeError('PRIVATE after-runtime')]
        self.mock['source_fingerprint'].side_effect = ['b'*64,'b'*64,RuntimeError('PRIVATE source')]
        self.mock['decision'].side_effect = ValueError('PRIVATE decision')
        with self.assertRaisesRegex(ValueError,'PRIVATE evaluation'):
            await self.execute()
        report = self.retained()
        self.assertEqual(len(report['runs']),2)
        self.assertEqual(report['active_evaluation']['dataset'],'bilingual-heldout-v2')
        self.assertEqual(report['evaluation_status'],'failed')
        self.assertFalse(report['source_unchanged'])
        self.assertEqual(set(report['finalization_failures']),
                         {'model_files_after','runtime_after','source_fingerprint','quality_decision'})
        self.assertEqual(report['quality_decision']['decision'],'block')
        self.assertFalse(report['quality_decision']['gates']['decision_evidence']['passed'])

    async def test_cleanup_failure_cannot_publish_allowance_after_completed_evaluation(self):
        self.runtime.stop.side_effect = RuntimeError('PRIVATE stop')
        self.mock['decision'].return_value = {'decision':'allow-local-quality'}
        with self.assertRaises(RuntimeError):
            await self.execute()
        report = self.retained()
        self.assertEqual(len(report['runs']),4)
        self.assertEqual(report['evaluation_status'],'completed')
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['finalization_status'],'failed')
        self.assertEqual(report['quality_decision']['decision'],'block')

    async def test_persistence_failure_chains_primary_error_and_preserves_prior_file(self):
        self.args.output.write_text('prior report')
        self.mock['require_baseline_artifacts'].side_effect = ValueError('PRIVATE original')
        checkpoints = []
        def preflight_then_fail(output,report):
            if checkpoints:
                raise OSError('PRIVATE disk full')
            write_report(output,report)
            checkpoints.append(output.read_bytes())
        with patch('rehearsal.workstation_final.write_report',side_effect=preflight_then_fail):
            with self.assertRaises(OSError) as error:
                await self.execute()
        self.assertIsInstance(error.exception.__cause__,ValueError)
        self.assertEqual(self.args.output.read_bytes(),checkpoints[0])
        self.assertEqual(json.loads(checkpoints[0])['report_stage'],'pre-start')

    async def test_persistence_failure_does_not_convert_cancellation_to_success_or_io_error(self):
        self.args.output.write_text('prior report')
        self.runtime.start.side_effect = asyncio.CancelledError()
        checkpoints = []
        def preflight_then_fail(output,report):
            if checkpoints:
                raise OSError('PRIVATE disk full')
            write_report(output,report)
            checkpoints.append(output.read_bytes())
        with patch('rehearsal.workstation_final.write_report',side_effect=preflight_then_fail):
            with self.assertRaises(asyncio.CancelledError) as error:
                await self.execute()
        self.assertIsInstance(error.exception.__cause__,OSError)
        self.assertEqual(self.args.output.read_bytes(),checkpoints[0])
        self.assertEqual(json.loads(checkpoints[0])['quality_decision']['decision'],'block')


class AtomicReportTests(unittest.TestCase):
    def test_complete_report_replaces_old_file_without_temporary_files(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)/'report.json'
            target.write_text('old report')
            write_report(target,{'decision':'block','text':'اختبار'})
            self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['text'],'اختبار')
            self.assertEqual(list(Path(folder).iterdir()),[target])

    def test_flush_replace_and_serialization_failures_preserve_old_report(self):
        for failure in ('flush','replace','serialize'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as folder:
                target = Path(folder)/'report.json'
                target.write_bytes(b'old verified report')
                with ExitStack() as stack:
                    report = {'decision':'block'}
                    if failure == 'serialize':
                        report['invalid'] = float('nan')
                    else:
                        function = 'os.fsync' if failure == 'flush' else 'os.replace'
                        stack.enter_context(patch('rehearsal.report_store.'+function,side_effect=OSError('PRIVATE failure')))
                    with self.assertRaises((OSError,ValueError)):
                        write_report(target,report)
                self.assertEqual(target.read_bytes(),b'old verified report')
                self.assertEqual(list(Path(folder).iterdir()),[target])


class FinalCliTests(unittest.TestCase):
    def test_cli_errors_are_type_only(self):
        args = ['final','--vllm-executable','fixture','--model-dir','fixture','--work-dir','fixture','--output','fixture']
        stderr = io.StringIO()
        with patch('sys.argv',args),patch('rehearsal.workstation_final.run',new=lambda args:'fixture'), \
             patch('rehearsal.workstation_final.asyncio.run',side_effect=ValueError('PRIVATE credential')),redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as error:
                main()
        self.assertEqual(error.exception.code,2)
        self.assertIn('ValueError',stderr.getvalue())
        self.assertNotIn('PRIVATE',stderr.getvalue())
