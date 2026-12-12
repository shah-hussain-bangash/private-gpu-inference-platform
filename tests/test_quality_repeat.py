"""Recorded-dimension/output audits use archived or modified synthetic copies only."""

from contextlib import redirect_stderr,redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from rehearsal import evaluate,quality_repeat as repeat
from rehearsal.quality_decision import ROOT


class QualityRepeatTests(unittest.TestCase):
    def suites(self):
        return [json.loads((ROOT/'evidence'/name).read_bytes()) for name in repeat.INPUTS]

    def test_original_records_match_without_erasing_source_or_runtime_limits(self):
        report=repeat.analyse()
        self.assertTrue(report['recorded_dimensions_match'])
        self.assertTrue(report['observed_outputs_reproduced'])
        self.assertEqual((report['retained_scored_request_positions'],report['completed_reference'],report['completed_repeat'],report['text_equal_completed_positions']),(120,120,120,120))
        self.assertEqual(report['source_relation'],{'same_git_revision':False,'same_declared_source_fingerprint':False})
        self.assertEqual(len(report['settings']['field_status']),13)
        self.assertEqual(report['model_artifacts']['known_files'],7)
        self.assertIn('Not provided',report['release_authorization'])
        self.assertTrue(any('Python/torch/transformers' in item for item in report['limits']))

    def test_same_outputs_do_not_override_changed_or_missing_settings_and_artifacts(self):
        for change in ('temperature','typed_zero','extra','missing_hardware','missing_settings','artifact'):
            left,right=self.suites()
            if change=='temperature': right['settings']['temperature']=0.2
            elif change=='typed_zero': right['settings']['temperature']=0.0
            elif change=='extra': right['settings']['PRIVATE-extra']={'token':'PRIVATE-value'}
            elif change=='missing_hardware': del right['hardware']
            elif change=='missing_settings': del right['settings']
            else: right['model_files'][0]['sha256']='0'*64
            with self.subTest(change=change):
                report=repeat.compare_suites(left,right)
                self.assertTrue(report['observed_outputs_reproduced'])
                self.assertFalse(report['recorded_dimensions_match'])
                self.assertNotIn('PRIVATE',json.dumps(report))
        left,right=self.suites();left['settings']['seed']=False
        with self.assertRaises(ValueError): repeat.compare_suites(left,right)

    def test_changed_wrong_text_is_detected_without_a_change_in_match_totals(self):
        left,right=self.suites()
        row=next(row for run in right['runs'] for row in run['cases'] if not row['exact_match'])
        case_id=row['id'];row['synthetic_observed_output']='OTHER_WRONG_OUTPUT'
        report=repeat.compare_suites(left,right)
        self.assertTrue(report['recorded_dimensions_match'])
        self.assertFalse(report['observed_outputs_reproduced'])
        self.assertEqual(report['text_equal_completed_positions'],119)
        changed=[entry for item in report['comparisons'] for entry in item['by_language'].values() if case_id in entry['nonreproduced_case_ids']]
        self.assertEqual(len(changed),1)
        self.assertEqual(changed[0]['strict_matches_reference'],changed[0]['strict_matches_repeat'])
        self.assertNotIn('OTHER_WRONG_OUTPUT',json.dumps(report))

    def test_matching_failed_requests_are_not_output_reproduction(self):
        left,right=self.suites()
        for suite in (left,right):
            run=suite['runs'][0];row=run['cases'][0]
            row.update(outcome='backend_failure',exact_match=False,synthetic_observed_output=None)
            for tally in (run['by_language'][row['language']],run['by_category'][row['category']][row['language']]):
                tally['completed']-=1;tally['matched']-=1
            run['status']='incomplete_serving'
        report=repeat.compare_suites(left,right)
        self.assertTrue(report['recorded_dimensions_match'])
        self.assertFalse(report['observed_outputs_reproduced'])
        self.assertEqual((report['completed_reference'],report['completed_repeat'],report['text_equal_completed_positions']),(119,119,119))
        self.assertEqual(report['retained_scored_request_positions'],120)

    def test_order_independence_and_malformed_trace_or_inventory_refusal(self):
        left,right=self.suites();expected=repeat.compare_suites(left,right)
        for suite in (left,right):
            suite['runs'].reverse();suite['model_files'].reverse()
            for run in suite['runs']:run['cases'].reverse()
        self.assertEqual(repeat.compare_suites(left,right),expected)
        for kind in ('duplicate_artifact','bad_size','bad_hash','fresh','trace','missing_variant','alias_type'):
            left,right=self.suites()
            if kind=='duplicate_artifact':right['model_files'].append(deepcopy(right['model_files'][0]))
            elif kind=='bad_size':right['model_files'][0]['bytes']=True
            elif kind=='bad_hash':right['model_files'][0]['sha256']='PRIVATE-invalid'
            elif kind=='fresh':right['runs'][0]['dataset']='synthetic-procurement-bilingual-heldout-v2'
            elif kind=='trace':right['runs'][0]['cases'][0]['synthetic_observed_output']='tampered'
            elif kind=='missing_variant':right['runs'].pop()
            else:right['runs'][0]['model']=True
            with self.subTest(kind=kind),self.assertRaises(ValueError):repeat.compare_suites(left,right)

    def test_fixed_exposed_reads_and_no_network_or_private_output(self):
        left,right=self.suites();left['provenance']={'private':'PRIVATE-provenance'}
        allowed={'bilingual-v1.json','bilingual-holdout-v1.json','bilingual-workstation-challenge-v1.json'}
        reader=Path.read_bytes
        def read(path):
            self.assertIn(path.name,allowed)
            return reader(path)
        with patch.object(Path,'read_bytes',autospec=True,side_effect=read),\
                patch.object(evaluate,'sample',side_effect=AssertionError('No model')) as sample,\
                patch.object(httpx,'AsyncClient',side_effect=AssertionError('No client')) as client:
            report=repeat.compare_suites(left,right)
        sample.assert_not_called();client.assert_not_called()
        self.assertNotIn('PRIVATE',json.dumps(report))
        self.assertNotIn('synthetic_observed_output',json.dumps(report))

    def test_cli_valid_drift_is_descriptive_and_invalid_json_is_sanitised(self):
        out=StringIO()
        with redirect_stdout(out):self.assertEqual(repeat.main([]),0)
        self.assertEqual(json.loads(out.getvalue()),repeat.analyse())
        left,right=self.suites();right['settings']['temperature']=0.2
        with patch.object(repeat,'analyse',return_value=repeat.compare_suites(left,right)),redirect_stdout(StringIO()) as out:
            self.assertEqual(repeat.main([]),0)
        self.assertFalse(json.loads(out.getvalue())['recorded_dimensions_match'])
        original=repeat.analyse
        for invalid in ('{"x":NaN}','{"source_unchanged":false,"source_unchanged":true}'):
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory);(root/'evidence').mkdir()
                for filename in repeat.INPUTS:(root/'evidence'/filename).write_text(invalid,encoding='utf-8')
                out,err=StringIO(),StringIO()
                with patch.object(repeat,'analyse',side_effect=lambda:original(root)),redirect_stdout(out),redirect_stderr(err):
                    self.assertEqual(repeat.main([]),2)
                self.assertEqual(out.getvalue(),'')
                self.assertNotIn(str(root),err.getvalue())
                self.assertNotIn('Traceback',err.getvalue())


if __name__ == '__main__':
    unittest.main()
