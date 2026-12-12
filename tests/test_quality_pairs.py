"""Archived/synthetic pair-level controls; no model or fresh held-out input."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx

from rehearsal import evaluate
from rehearsal.quality_pairs import analyse
from rehearsal.quality_decision import ROOT


class LanguagePairTests(unittest.TestCase):
    def suite(self):
        return json.loads((ROOT/'evidence/quality-serving-recovery.json').read_bytes())

    def test_joint_totals_and_hidden_regression_replay_from_retained_traces(self):
        report=analyse(self.suite())
        self.assertEqual((report['pairs'],report['case_ids'],report['new_model_requests']),(30,60,0))
        dev,old,challenge=report['datasets']
        self.assertEqual([row['pairs'] for row in report['datasets']],[9,12,9])
        self.assertEqual([row['counts_by_variant']['task-routed']['both_correct'] for row in report['datasets']],[9,10,5])
        self.assertEqual([row['counts_by_variant']['bilingual-fewshot-v1']['both_correct'] for row in report['datasets']],[9,10,9])
        self.assertEqual(old['joint_transitions'],{'both_jointly_correct':9,'recovered_joint_pair':1,'regressed_joint_pair':1,'neither_jointly_correct':1})
        details={row['pair_id']:row for row in old['changed_or_not_jointly_correct_pairs']}
        self.assertEqual(details['holdout-uncertainty-02']['joint_transition'],'regressed_joint_pair')
        self.assertEqual(details['holdout-uncertainty-02']['cohort'],'required_abstention')
        self.assertEqual(details['holdout-source-04']['joint_transition'],'recovered_joint_pair')
        self.assertEqual(old['counts_by_variant']['bilingual-fewshot-v1']['english_only_correct'],2)
        for row in report['datasets']:
            self.assertTrue(all(c['pairs_with_incomplete_request']==0 for c in row['completion_by_variant'].values()))

    def test_pairing_is_order_independent(self):
        suite=self.suite();expected=analyse(suite);suite['runs'].reverse()
        for row in suite['runs']: row['cases'].reverse()
        self.assertEqual(analyse(suite),expected)

    def test_invalid_trace_source_duplicate_or_nonexposed_input_is_refused(self):
        for mutation in ('trace','duplicate','fresh','source','missing'):
            suite=self.suite()
            if mutation=='trace': suite['runs'][0]['cases'][0]['synthetic_observed_output']='tampered'
            elif mutation=='duplicate': suite['runs'].append(deepcopy(suite['runs'][0]))
            elif mutation=='fresh': suite['runs'][0]['dataset']='synthetic-procurement-bilingual-heldout-v2'
            elif mutation=='source': suite['source_unchanged']=False
            else: suite['runs'].pop()
            with self.subTest(mutation=mutation),self.assertRaises(ValueError): analyse(suite)

    def test_incomplete_request_retains_pair_denominator_and_separate_completion(self):
        suite=self.suite();run=suite['runs'][-1]
        self.assertEqual(run['prompt_variant'],'bilingual-fewshot-v1')
        row=next(row for row in run['cases'] if row['language']=='en')
        row.update(outcome='backend_failure',exact_match=False,synthetic_observed_output=None)
        for tally in (run['by_language']['en'],run['by_category'][row['category']]['en']):
            tally['completed']-=1;tally['matched']-=1
        run['status']='incomplete_serving'
        result=analyse(suite)['datasets'][-1]
        counts=result['counts_by_variant']['bilingual-fewshot-v1'];completion=result['completion_by_variant']['bilingual-fewshot-v1']
        self.assertEqual((result['pairs'],sum(counts.values()),counts['both_correct'],counts['arabic_only_correct']),(9,9,8,1))
        self.assertEqual(completion,{'pairs':9,'both_requests_completed':8,'pairs_with_incomplete_request':1,'completed_requests':17})

    def test_offline_fixed_exposed_reads_and_private_payload_exclusion(self):
        suite=self.suite();suite['provenance']={'private':'PRIVATE-PROVENANCE'}
        allowed={name+'.json' for name in ('bilingual-v1','bilingual-holdout-v1','bilingual-workstation-challenge-v1')}
        reader=Path.read_bytes
        def read(path):
            self.assertIn(path.name,allowed)
            return reader(path)
        with patch.object(Path,'read_bytes',autospec=True,side_effect=read),\
                patch.object(evaluate,'sample',side_effect=AssertionError('No model')) as sample,\
                patch.object(httpx,'AsyncClient',side_effect=AssertionError('No client')) as client:
            result=analyse(suite)
        sample.assert_not_called();client.assert_not_called()
        self.assertNotIn('PRIVATE-PROVENANCE',json.dumps(result))
        self.assertNotIn('synthetic_observed_output',json.dumps(result))

    def test_cli_replay_digest_and_sanitised_strict_failures(self):
        path=ROOT/'evidence/quality-serving-recovery.json'
        run=subprocess.run([sys.executable,'-m','rehearsal.quality_pairs',str(path)],capture_output=True,text=True,cwd=ROOT)
        self.assertEqual(run.returncode,0,run.stderr)
        expected=analyse(self.suite());expected['input_report_sha256']=sha256(path.read_bytes()).hexdigest()
        self.assertEqual(json.loads(run.stdout),expected)
        for invalid in ('{}','{"source_unchanged":false,"source_unchanged":true}','{"extra":NaN}'):
            with tempfile.TemporaryDirectory() as directory:
                private=Path(directory)/'PRIVATE-input.json';private.write_text(invalid,encoding='utf-8')
                failed=subprocess.run([sys.executable,'-m','rehearsal.quality_pairs',str(private)],capture_output=True,text=True,cwd=ROOT)
            self.assertEqual(failed.returncode,2)
            self.assertEqual(failed.stdout,'')
            self.assertNotIn('PRIVATE',failed.stderr)
            self.assertNotIn('Traceback',failed.stderr)


if __name__ == '__main__':
    unittest.main()
