"""Archived/synthetic diagnostics; no model calls or held-out evaluation."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from rehearsal.quality_decision import ROOT
from rehearsal.quality_errors import analyse, error_category


class ErrorAnalysisTests(unittest.TestCase):
    def suite(self):
        return json.loads((ROOT/'evidence/quality-serving-recovery.json').read_bytes())

    def test_equal_arabic_totals_do_not_hide_required_abstention_regression(self):
        report = analyse(self.suite())
        self.assertEqual((report['case_ids'], report['english_arabic_pairs']), (60,30))
        holdout, = [row for row in report['datasets'] if row['case_ids'] == 24]
        ar = holdout['by_language']['ar']
        self.assertEqual(ar['paired_transitions'], {'both_correct':9,'recovered':1,'regressed':1,'both_wrong':1})
        cohort = ar['cohorts']['required_abstention']
        self.assertEqual(cohort['cases'], 2)
        self.assertEqual(cohort['baseline']['strict_matches'], 2)
        self.assertEqual(cohort['candidate']['strict_matches'], 1)
        regression, = [row for row in holdout['changed_or_wrong_cases'] if row['transition'] == 'regressed']
        self.assertEqual(regression['id'], 'holdout-uncertainty-02-ar')
        self.assertEqual(regression['candidate_error'], 'required_abstention_contract_violation')
        serialised = json.dumps(report)
        self.assertNotIn('synthetic_observed_output', serialised)

    def test_incomplete_and_format_diagnostics_do_not_become_matches(self):
        case = {'category':'abstention', 'expected':'UNKNOWN'}
        row = {'outcome':'completed', 'exact_match':False, 'synthetic_observed_output':'"UNKNOWN"'}
        self.assertEqual(error_category(case, row), 'strict_format_variant')
        row['synthetic_observed_output'] = '5'
        self.assertEqual(error_category(case, row), 'required_abstention_contract_violation')
        row['outcome'] = 'http_503'
        self.assertEqual(error_category(case, row), 'request_incomplete')
        for category, output, expected in (
            ('citation','S9','wrong_source_id'), ('citation','F','citation_contract_violation'),
            ('citation','UNKNOWN','supported_answer_withheld'), ('extraction','7','strict_value_mismatch'),
        ):
            self.assertEqual(error_category({'category':category,'expected':'S1' if category=='citation' else '8'},
                {'outcome':'completed','exact_match':False,'synthetic_observed_output':output}), expected)

    def test_malformed_trace_duplicate_runs_and_fresh_data_are_rejected(self):
        for change in ('trace','duplicate','fresh','missing','source'):
            suite = self.suite()
            if change == 'trace': suite['runs'][0]['cases'][0]['synthetic_observed_output'] = 'tampered'
            elif change == 'duplicate': suite['runs'].append(deepcopy(suite['runs'][0]))
            elif change == 'fresh': suite['runs'][0]['dataset'] = 'synthetic-procurement-bilingual-heldout-v2'
            elif change == 'missing': suite['runs'].pop(0)
            else: suite['source_unchanged'] = False
            with self.subTest(change=change), self.assertRaises(ValueError):
                analyse(suite)

    def test_case_order_does_not_change_transition_or_cohort_counts(self):
        suite = self.suite()
        original = analyse(suite)
        suite['runs'].reverse()
        for run in suite['runs']:
            run['cases'].reverse()
        self.assertEqual(analyse(suite), original)

    def test_cli_is_offline_and_emits_input_digest_without_authorizing_release(self):
        path = ROOT/'evidence/quality-serving-recovery.json'
        run = subprocess.run([sys.executable, '-m', 'rehearsal.quality_errors', str(path)],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report, json.loads((ROOT/'evidence/bilingual-error-analysis.json').read_bytes()))
        self.assertEqual(report['input_report_sha256'], sha256(path.read_bytes()).hexdigest())
        self.assertIn('Not provided', report['release_authorization'])
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder)/'bad.json'
            broken.write_text('{}')
            failed = subprocess.run([sys.executable, '-m', 'rehearsal.quality_errors', str(broken)],
                                    capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(failed.returncode, 2)
        self.assertEqual(failed.stdout, '')
        self.assertNotIn('Traceback', failed.stderr)
