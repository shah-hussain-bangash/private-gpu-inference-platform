"""Strict traffic policy distinguishes observed failure, valid pass and invalid evidence."""

from contextlib import redirect_stdout
import copy
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from rehearsal.evaluate import DATASETS,load_dataset
from rehearsal.promotion_traffic_gate import CALLER,CHECKPOINT,assess,main
from rehearsal.rollout_probe import PHASES,summarize


class TrafficGateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        (self.root/'promotion-correlation').mkdir()
        dataset,digest,_=load_dataset(DATASETS['bilingual-holdout-v1'])
        self.phases=dict(zip(PHASES['promotion'],(0,2.5,3,5.5,6,9)))
        samples=[];counter=0
        for worker in (1,2):
            for start in (.5,3.5,6.5,9.1):
                rows=[];start+=worker*.01
                for language in ('en','ar'):
                    counter+=1
                    rows.append(dict(language=language,outcome='completed',exact_match=True,
                        started_seconds=start,completed_seconds=start+.1,
                        diagnostic=dict(probe_id=f'{counter:032x}',events=[],events_dropped=0)))
                    start+=.1
                samples.append(dict(worker=worker,started_seconds=start-.2,completed_seconds=start,requests=rows))
        self.caller=dict(schema_version=1,scenario='promotion',caller_loops=2,dataset=dataset,dataset_sha256=digest,
            probed_case_ids=['holdout-source-01-ar','holdout-source-01-en'],request_timeout_seconds=1.,
            pause_between_pairs_seconds=.1,checkpoint_write_errors=0,phase_elapsed_seconds=self.phases,samples=samples)
        self.write()

    def write(self):
        pairs=[dict(started=p['started_seconds'],completed=p['completed_seconds'],requests=p['requests']) for p in self.caller['samples']]
        self.caller['summary']=summarize(self.phases,pairs)
        checkpoint=[dict(type='start',**{k:self.caller[k] for k in ('schema_version','scenario','dataset','dataset_sha256','request_timeout_seconds')})]
        checkpoint.extend(dict(type='request',worker=p['worker'],**r) for p in self.caller['samples'] for r in p['requests'])
        checkpoint.append(dict(type='finished',summary=self.caller['summary'],phase_elapsed_seconds=self.phases))
        (self.root/CALLER).write_text(json.dumps(self.caller),encoding='utf-8')
        (self.root/CHECKPOINT).write_text('\n'.join(json.dumps(r) for r in checkpoint),encoding='utf-8')

    def test_clean_fixture_allows_only_scoped_observed_traffic(self):
        result=assess(self.root)
        self.assertEqual(result['decision'],'allow')
        self.assertEqual(result['request_count'],16)
        self.assertEqual(result['by_language']['ar'],dict(attempted=8,completed=8,matched=8))
        with redirect_stdout(io.StringIO()):self.assertEqual(main([str(self.root)]),0)

    def test_one_timeout_blocks_even_when_every_window_has_correct_samples(self):
        row=self.caller['samples'][0]['requests'][0];row.update(outcome='client_timeout',exact_match=False)
        self.write();result=assess(self.root)
        self.assertTrue(result['checks']['stable_windows_observed'])
        self.assertEqual(result['decision'],'block')
        self.assertFalse(result['checks']['all_requests_complete'])
        with redirect_stdout(io.StringIO()):self.assertEqual(main([str(self.root)]),1)

    def test_wrong_completed_output_blocks(self):
        self.caller['samples'][0]['requests'][1]['exact_match']=False;self.write()
        result=assess(self.root)
        self.assertTrue(result['checks']['all_requests_complete'])
        self.assertFalse(result['checks']['all_completed_outputs_correct'])
        self.assertEqual(result['decision'],'block')

    def test_forged_summary_and_dropped_request_cannot_allow(self):
        raw=json.loads((self.root/CALLER).read_text());raw['summary']['correct_pairs']=999
        (self.root/CALLER).write_text(json.dumps(raw))
        self.assertEqual(assess(self.root)['decision'],'block')
        self.write();rows=(self.root/CHECKPOINT).read_text().splitlines();rows.pop(1)
        (self.root/CHECKPOINT).write_text('\n'.join(rows))
        self.assertFalse(assess(self.root)['checks']['checkpoint_requests_match'])

    def test_changed_timeout_is_invalid_instead_of_a_silent_policy_relaxation(self):
        self.caller['request_timeout_seconds']=2.;self.write()
        with redirect_stdout(io.StringIO()):self.assertEqual(main([str(self.root)]),2)

    def test_partial_capture_cannot_claim_the_finished_window(self):
        self.caller['samples'][-1]['completed_seconds']=8
        # Keep request timings internally consistent while ending before the finish marker.
        for row in self.caller['samples'][-1]['requests']:
            row['started_seconds']=7.5;row['completed_seconds']=7.6
        self.caller['samples'][-1]['started_seconds']=7.5
        self.write();self.assertFalse(assess(self.root)['checks']['both_callers_reach_finish'])

    def test_duplicate_ids_and_dropped_diagnostics_block(self):
        rows=[r for p in self.caller['samples'] for r in p['requests']]
        rows[1]['diagnostic']['probe_id']=rows[0]['diagnostic']['probe_id']
        rows[0]['diagnostic']['events_dropped']=1;self.write()
        result=assess(self.root)
        self.assertFalse(result['checks']['unique_probe_ids']);self.assertFalse(result['checks']['diagnostics_complete'])

    def test_ambiguous_nonfinite_and_missing_inputs_are_sanitized(self):
        for raw in ('{"PRIVATE":NaN}','{"schema_version":0,"schema_version":1}', 'PRIVATE malformed'):
            (self.root/CALLER).write_text(raw)
            output=io.StringIO()
            with redirect_stdout(output):self.assertEqual(main([str(self.root)]),2)
            self.assertNotIn('PRIVATE',output.getvalue());self.assertNotIn(str(self.root),output.getvalue())
        (self.root/CALLER).unlink()
        with redirect_stdout(io.StringIO()):self.assertEqual(main([str(self.root)]),2)

    def test_boolean_flags_or_reversed_timing_are_invalid(self):
        original=copy.deepcopy(self.caller)
        for invalid in ('boolean','reversed','schema','private_outcome'):
            self.caller=copy.deepcopy(original)
            if invalid=='boolean':self.caller['samples'][0]['requests'][0]['exact_match']=1
            elif invalid=='reversed':self.caller['samples'][0]['requests'][0]['completed_seconds']=0
            elif invalid=='schema':self.caller['schema_version']=True
            else:self.caller['samples'][0]['requests'][0].update(outcome='PRIVATE-outcome',exact_match=False)
            self.write()
            output=io.StringIO()
            with self.subTest(invalid=invalid),redirect_stdout(output):
                self.assertEqual(main([str(self.root)]),2)
            self.assertNotIn('PRIVATE',output.getvalue())

    def test_retained_real_ci_timeout_blocks_with_matching_checkpoint(self):
        archive=Path(__file__).resolve().parents[1]/'evidence/promotion-continuity-49722895743.zip'
        self.assertEqual(sha256(archive.read_bytes()).hexdigest(),'1ca7cac3eee11c5efaf10ec46c8f02b01c1fc26053798a0d82d69727c2a9c5d3')
        with zipfile.ZipFile(archive) as z:
            for name in (CALLER,CHECKPOINT):(self.root/name).write_bytes(z.read(name))
        result=assess(self.root)
        self.assertEqual(result['decision'],'block')
        self.assertEqual(result['computed_summary']['request_outcomes'],{'completed':333,'client_timeout':1})
        self.assertEqual(result['by_language']['en']['completed'],166)
        self.assertEqual(result['by_language']['ar']['completed'],167)
        self.assertEqual([key for key,value in result['checks'].items() if not value],['all_requests_complete'])
