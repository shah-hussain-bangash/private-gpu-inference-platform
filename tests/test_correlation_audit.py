import asyncio
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from rehearsal.correlation_audit import audit, main
from rehearsal.rollout_probe import sample_correlated_probe


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/'isolated-correlation').mkdir()
        rows, traces = [], []
        for i, language in enumerate(('en','ar'), 1):
            pid, rid = f'{i:032x}', f'{i+2:032x}'
            rows.append(dict(language=language, outcome='completed', exact_match=True,
                started_seconds=1, completed_seconds=1.1, diagnostic=dict(probe_id=pid,
                request_id=rid, status=200, model_revision='local-stable', events=[], events_dropped=0)))
            for component, event in [('gateway','request.received'),('upstream','request.received'),('gateway','gateway.observation')]:
                traces.append(dict(probe_id=pid,component=component,event=event,elapsed_ms=1,
                    monotonic_seconds=1,request_id=rid,outcome='completed'))
        summary = dict(sample_pairs=1,incomplete_pairs=0,incorrect_pairs=0,correct_pairs=1,
                       request_outcomes={'completed':2})
        metadata = dict(schema_version=1,scenario='isolated',dataset='synthetic',dataset_sha256='a'*64,request_timeout_seconds=1)
        self.caller = dict(**metadata,summary=summary,samples=[{'requests':rows}],checkpoint_write_errors=0)
        self.checkpoint = [dict(type='start',**metadata)] + [dict(type='request',worker=1,**row) for row in rows] + [dict(type='finished',summary=summary)]
        self.trace = dict(schema_version=1,records=traces,rejected_or_overflow_rows=0)
        self.write()

    def write(self):
        (self.root/'isolated-stable-observations.json').write_text(json.dumps(self.caller),encoding='utf-8')
        (self.root/'isolated-correlation/kind-isolated-phases.progress.jsonl').write_text(
            '\n'.join(json.dumps(row) for row in self.checkpoint),encoding='utf-8')
        (self.root/'isolated-correlation/trace-owned.json').write_text(json.dumps(self.trace),encoding='utf-8')

    def test_complete_fixture_and_cli(self):
        result = audit(self.root)
        self.assertTrue(result['passed'])
        self.assertEqual(result['requests'],2)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root)]),0)

    def test_duplicate_receipt_blocks_claim(self):
        self.trace['records'].append(self.trace['records'][0])
        self.write()
        self.assertFalse(audit(self.root)['checks']['one_gateway_receipt_per_request'])

    def test_forged_summary_and_id_are_rejected(self):
        self.caller['summary']['correct_pairs'] = True
        self.trace['records'][2]['request_id'] = 'f'*32
        self.write()
        result = audit(self.root)
        self.assertFalse(result['checks']['reported_totals_match'])
        self.assertFalse(result['checks']['gateway_response_ids_and_outcomes_match'])

    def test_partial_checkpoint_and_trace_loss_cannot_pass(self):
        self.checkpoint.pop()
        self.trace['rejected_or_overflow_rows'] = 1
        self.write()
        result = audit(self.root)
        self.assertFalse(result['checks']['checkpoint_start_and_finish'])
        self.assertFalse(result['checks']['trace_export_not_truncated'])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root)]),1)

    def test_invalid_input_is_sanitised(self):
        (self.root/'isolated-stable-observations.json').write_text('PRIVATE malformed',encoding='utf-8')
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main([str(self.root)]),2)
        self.assertNotIn('PRIVATE',output.getvalue())
        self.assertNotIn(str(self.root),output.getvalue())

    def test_archived_run_retains_counts_but_exposes_late_diagnostic_mutation(self):
        archive = Path(__file__).resolve().parents[1]/'evidence/kubernetes-correlation-47827571178.zip'
        # Fixed repository-owned archive; no arbitrary ZIP extraction is exposed by the CLI.
        with zipfile.ZipFile(archive) as zipped:
            for name in zipped.namelist():
                if name == 'isolated-stable-observations.json' or name.startswith('isolated-correlation/') and name.endswith(('.json','.jsonl')):
                    target = self.root/name
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(zipped.read(name))
        (self.root/'isolated-correlation/trace-owned.json').unlink()
        result = audit(self.root)
        self.assertEqual(result['requests'],94)
        self.assertEqual(result['gateway_ids_and_outcomes_matched'],94)
        self.assertEqual([key for key,value in result['checks'].items() if not value],['checkpoint_requests_match'])


    def test_archived_connection_timeout_remains_failed_with_complete_checkpoint(self):
        archive = Path(__file__).resolve().parents[1]/'evidence/kubernetes-correlation-48955351280.zip'
        with zipfile.ZipFile(archive) as zipped:
            for name in zipped.namelist():
                if name == 'isolated-stable-observations.json' or name.startswith('isolated-correlation/') and name.endswith(('.json','.jsonl')):
                    target = self.root/name
                    self.assertTrue(target.resolve().is_relative_to(self.root.resolve()))
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(zipped.read(name))
        (self.root/'isolated-correlation/trace-owned.json').unlink()
        result = audit(self.root)
        self.assertFalse(result['passed'])
        self.assertEqual(result['requests'],86)
        self.assertEqual(result['unique_probe_ids'],86)
        self.assertEqual(result['computed_summary'],dict(sample_pairs=43,incomplete_pairs=1,
            incorrect_pairs=0,correct_pairs=42,request_outcomes={'completed':85,'client_timeout':1}))
        self.assertEqual(result['gateway_ids_and_outcomes_matched'],85)
        self.assertEqual(result['rejected_trace_rows'],0)
        self.assertEqual({key for key,value in result['checks'].items() if not value},{
            'all_requests_complete_and_correct','stable_success_response_metadata',
            'one_gateway_receipt_per_request','one_upstream_receipt_per_request',
            'gateway_response_ids_and_outcomes_match'})
        caller = json.loads((self.root/'isolated-stable-observations.json').read_text())
        failed = [row for pair in caller['samples'] for row in pair['requests'] if row['outcome'] != 'completed']
        self.assertEqual(len(failed),1)
        self.assertEqual(failed[0]['language'],'ar')
        self.assertNotIn('request_id',failed[0]['diagnostic'])
        events = failed[0]['diagnostic']['events']
        self.assertEqual([event['event'] for event in events],[
            'connection.connect_tcp.started','connection.connect_tcp.failed','caller.failure'])
        self.assertEqual(events[1]['exception_type'],'ConnectTimeout')
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root)]),1)


class SnapshotTests(unittest.IsolatedAsyncioTestCase):
    async def test_late_generator_cleanup_cannot_mutate_returned_diagnostic(self):
        callbacks = []
        async def sample(*args,**kwargs):
            callbacks.append(kwargs['request_trace'])
            return ('expected','completed')
        with patch('rehearsal.rollout_probe.sample',side_effect=sample):
            _, diagnostic = await sample_correlated_probe(None,None)
        before = json.dumps(diagnostic,sort_keys=True)
        await callbacks[0]('http11.receive_response_body.failed',{'exception':GeneratorExit()})
        await asyncio.sleep(0)
        self.assertEqual(json.dumps(diagnostic,sort_keys=True),before)
