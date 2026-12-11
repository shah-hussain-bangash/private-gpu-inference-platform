"""Mocked final-run progress and filesystem failures; no held-out inference/approval."""

import asyncio
from contextlib import ExitStack, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.workstation_final import run
from rehearsal.report_store import write_report


class FinalProgressTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.args = SimpleNamespace(vllm_executable='/fixture/vllm',model_dir='/fixture/model',
                                    work_dir=self.temp.name,output=Path(self.temp.name)/'report.json')
        self.runtime = SimpleNamespace(start=AsyncMock(),stop=AsyncMock(),origin='http://127.0.0.1:1')
        stack = ExitStack()
        self.addCleanup(stack.close)
        values = dict(require_review={'status':'SYNTHETIC TEST ONLY'},OwnedVllm=self.runtime,
                      source_fingerprint='b'*64,require_baseline_artifacts=([],{}),
                      runtime_snapshot={'fixture':'not GPU'},require_baseline_runtime=None,
                      artifact_manifest=[],create_app=object(),decision={'decision':'block'},
                      evaluate={'cases':[],'by_language':{}},VllmBackend=object())
        self.mock = {name:stack.enter_context(patch('rehearsal.workstation_final.'+name,return_value=value))
                     for name,value in values.items()}
        stack.enter_context(patch('rehearsal.workstation_final.subprocess.check_output',side_effect=['','a'*40]))

    def retained(self):
        raw = self.args.output.read_text(encoding='utf-8')
        self.assertNotIn('PRIVATE',raw)
        return json.loads(raw)

    async def execute(self):
        with redirect_stdout(io.StringIO()):
            return await run(self.args)

    def assert_blocked_progress(self, report, completed):
        self.assertEqual(report['report_stage'],'in-progress')
        self.assertEqual(len(report['runs']),completed)
        self.assertEqual(report['execution_status'],'running')
        self.assertEqual(report['evaluation_status'],'running')
        self.assertEqual(report['quality_decision']['decision'],'block')
        self.assertNotIn('active_evaluation',report)
        self.assertNotIn('finalization_status',report)
        from rehearsal.quality_decision import load_contract
        from rehearsal.workstation_provenance import final_provenance_gates
        self.assertFalse(final_provenance_gates(report,load_contract()[0])['execution_completed']['passed'])

    async def test_completed_comparison_is_saved_before_the_next_one(self):
        calls = []
        async def measured(*args,**kwargs):
            if calls:
                self.assert_blocked_progress(self.retained(),len(calls))
            else:
                self.assertEqual(self.retained()['report_stage'],'pre-start')
            calls.append(kwargs['prompt_variant'])
            return {'cases':[],'by_language':{}}
        self.mock['evaluate'].side_effect = measured
        report = await self.execute()
        self.assertEqual(len(calls),4)
        self.assertEqual(len(report['runs']),4)
        self.assertEqual(report['report_stage'],'final-attempt')
        self.assertEqual(report,self.retained())

    async def test_later_evaluation_and_final_save_failure_preserve_completed_progress(self):
        self.mock['evaluate'].side_effect = [{'cases':[],'by_language':{}},ValueError('PRIVATE evaluation')]
        def save(output,report):
            if report['report_stage'] == 'final-attempt':
                raise OSError('PRIVATE final save')
            write_report(output,report)
        with patch('rehearsal.workstation_final.write_report',side_effect=save):
            with self.assertRaises(OSError) as caught:
                await self.execute()
        self.assertIsInstance(caught.exception.__cause__,ValueError)
        self.assert_blocked_progress(self.retained(),1)
        self.runtime.stop.assert_awaited_once()

    async def test_failed_progress_save_stops_later_evaluations_and_retains_final_failure(self):
        def save(output,report):
            if report['report_stage'] == 'in-progress':
                self.assertEqual(self.retained()['report_stage'],'pre-start')
                raise OSError('PRIVATE progress save')
            write_report(output,report)
        with patch('rehearsal.workstation_final.write_report',side_effect=save):
            with self.assertRaises(OSError):
                await self.execute()
        self.assertEqual(self.mock['evaluate'].await_count,1)
        report = self.retained()
        self.assertEqual(report['failure'],{'type':'OSError','step':'evaluation-checkpoint'})
        self.assertEqual(len(report['runs']),1)
        self.assertEqual(report['evaluation_status'],'failed')
        self.assertEqual(report['quality_decision']['decision'],'block')
        self.assertNotIn('active_evaluation',report)
        self.runtime.stop.assert_awaited_once()

    async def test_cancellation_and_final_save_failure_leave_only_blocked_progress(self):
        self.mock['evaluate'].side_effect = [{'cases':[],'by_language':{}},asyncio.CancelledError()]
        def save(output,report):
            if report['report_stage'] == 'final-attempt':
                raise OSError('PRIVATE final save')
            write_report(output,report)
        with patch('rehearsal.workstation_final.write_report',side_effect=save):
            with self.assertRaises(asyncio.CancelledError) as caught:
                await self.execute()
        self.assertIsInstance(caught.exception.__cause__,OSError)
        self.assert_blocked_progress(self.retained(),1)
        self.runtime.stop.assert_awaited_once()


if __name__ == '__main__':
    unittest.main()
