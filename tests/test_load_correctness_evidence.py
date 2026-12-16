"""Known load-probe answers and language mix matter independently of completion."""

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal.compare_hosting import compare, main
from rehearsal.production_review import build
import test_hosting_comparison as hosting_fixture
import test_production_readiness as compiler_fixture


def example(name):
    session, quality = hosting_fixture.example(name, '8' if name == 'private' else '12')
    for profile in session['profiles']:
        profile['exact_match'] = {lang: {'attempted': 10, 'matched': 10} for lang in ('en', 'ar')}
    return session, quality


class LoadCorrectnessEvidenceTests(unittest.TestCase):
    def review(self, private, managed):
        return compare(*private, *managed, max_p95='500', min_throughput='1')

    def test_completed_wrong_private_answers_remove_eligibility_and_cost_comparison(self):
        for index in (0, 1):
            with self.subTest(profile=index):
                private, managed = example('private'), example('managed')
                private[0]['profiles'][index]['exact_match']['ar']['matched'] = 9
                result = self.review(private, managed)
                self.assertEqual(result['status'], 'only_managed_meets_thresholds')
                self.assertTrue(result['private_gpu']['load_completed'])
                self.assertFalse(result['private_gpu']['load_outputs_correct'])
                self.assertIsNone(result['cost_per_1000_measured_successes'])

    def test_completed_wrong_managed_answers_remove_eligibility(self):
        private, managed = example('private'), example('managed')
        managed[0]['profiles'][1]['exact_match']['en']['matched'] = 9
        result = self.review(private, managed)
        self.assertEqual(result['status'], 'only_private_meets_thresholds')
        self.assertIsNone(result['cost_per_1000_measured_successes'])

    def test_valid_both_language_counts_remain_eligible(self):
        result = self.review(example('private'), example('managed'))
        self.assertEqual(result['status'], 'lower_measured_cost_private')
        self.assertTrue(result['private_gpu']['load_outputs_correct'])
        self.assertTrue(result['managed']['load_outputs_correct'])

    def test_missing_load_answer_evidence_is_not_assumed_correct(self):
        private, managed = example('private'), example('managed')
        del private[0]['profiles'][0]['exact_match']
        with self.assertRaises(ValueError):
            self.review(private, managed)

    def test_malformed_language_counts_and_noninteger_counts_are_invalid(self):
        for value in (None, {}, {'en': {'attempted': 20, 'matched': 20}},
                      {'en': {'attempted': 10, 'matched': True}, 'ar': {'attempted': 10, 'matched': 10}},
                      {'en': {'attempted': 10.0, 'matched': 10}, 'ar': {'attempted': 10, 'matched': 10}},
                      {'en': {'attempted': 10, 'matched': 11}, 'ar': {'attempted': 10, 'matched': 10}}):
            with self.subTest(value=value):
                private, managed = example('private'), example('managed')
                private[0]['profiles'][0]['exact_match'] = value
                with self.assertRaises(ValueError):
                    self.review(private, managed)

    def test_different_load_language_mixes_are_not_comparable(self):
        private, managed = example('private'), example('managed')
        managed[0]['profiles'][1]['exact_match'] = {'en': {'attempted': 9, 'matched': 9},
                                                  'ar': {'attempted': 11, 'matched': 11}}
        with self.assertRaises(ValueError):
            self.review(private, managed)

    def test_outcome_and_answer_counts_cannot_exceed_completed_requests(self):
        private, managed = example('private'), example('managed')
        for outcomes in ({'completed': 19}, {'completed': 19, 'client_timeout': 1},
                         {'completed': 20.0}, {'completed': True}):
            with self.subTest(outcomes=outcomes):
                private[0]['profiles'][0]['outcomes'] = outcomes
                with self.assertRaises(ValueError):
                    self.review(private, managed)

    def test_coherent_incomplete_load_stays_failed_without_inventing_corruption(self):
        private, managed = example('private'), example('managed')
        profile = private[0]['profiles'][1]
        profile['outcomes'] = {'completed': 19, 'client_timeout': 1}
        profile['exact_match']['ar']['matched'] = 9
        profile['successful_requests_per_second'] = 1.9
        result = self.review(private, managed)
        self.assertEqual(result['status'], 'only_managed_meets_thresholds')
        self.assertFalse(result['private_gpu']['load_completed'])
        self.assertFalse(result['private_gpu']['load_outputs_correct'])

    def test_advisory_capacity_does_not_pass_a_wrong_known_answer(self):
        fixture = compiler_fixture.EvidenceCompilerTests('test_empty_and_valid_expected_tracks')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        session, quality = fixture.hardware_and_quality()
        for profile in session['profiles']:
            profile['exact_match'] = {lang: {'attempted': 4, 'matched': 4} for lang in ('en', 'ar')}
        session['profiles'][1]['exact_match']['ar']['matched'] = 3
        fixture.save('private_session', session)
        fixture.save('private_quality', quality)
        result = build(fixture.args)
        self.assertEqual(result.checks['Bilingual model quality'].status, 'passed')
        self.assertEqual(result.checks['Capacity targets'].status, 'failed')

    def test_cli_rejects_missing_evidence_and_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / f'{index}.json' for index in range(4)]
            command = ['compare_hosting', '--max-p95-first-delta-ms', '500', '--min-throughput', '1']
            for option, path in zip(('private-session', 'private-quality', 'managed-session', 'managed-quality'), paths):
                command += ['--' + option, str(path)]
            original = [*example('private'), *example('managed')]
            for mode in ('missing', 'duplicate'):
                values = deepcopy(original)
                if mode == 'missing':
                    del values[0]['profiles'][0]['exact_match']
                for path, value in zip(paths, values):
                    raw = json.dumps(value)
                    if mode == 'duplicate' and path == paths[0]:
                        raw = raw.replace('"matched": 10', '"matched": 0,"matched": 10', 1)
                    path.write_text(raw, encoding='utf-8')
                with self.subTest(mode=mode), patch('sys.argv', command), \
                        redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as error:
                        main()
                    self.assertEqual(error.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
