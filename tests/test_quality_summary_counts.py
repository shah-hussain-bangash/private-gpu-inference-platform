"""Declared quality summary validation; no models or independent labels."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal.compare_hosting import compare, main
from rehearsal.production_review import build
import test_hosting_comparison as fixture
import test_production_readiness as compiler_fixture


class QualitySummaryCountTests(unittest.TestCase):
    def inputs(self):
        return fixture.example('private', '8'), fixture.example('managed', '12')

    def compare(self, private, managed):
        return compare(*private, *managed, max_p95='500', min_throughput='1')

    def test_boolean_counts_cannot_be_one_successful_case(self):
        private, managed = self.inputs()
        for side in (private, managed):
            side[1]['by_language']['ar'] = dict(attempted=True, completed=True, matched=True)
        with self.assertRaises(ValueError):
            self.compare(private, managed)

    def test_counter_fields_require_actual_integers(self):
        for key in ('attempted', 'completed', 'matched'):
            for value in (True, 9.0, '9', None):
                with self.subTest(key=key, value=value):
                    private, managed = self.inputs()
                    private[1]['by_language']['ar'][key] = value
                    with self.assertRaises(ValueError):
                        self.compare(private, managed)

    def test_fractional_matches_cannot_satisfy_a_low_declared_threshold(self):
        private, managed = self.inputs()
        for side in (private, managed):
            side[1]['min_exact_match_each_language'] = '.01'
        private[1]['by_language']['ar']['matched'] = .5
        with self.assertRaises(ValueError):
            self.compare(private, managed)

    def test_zero_threshold_cannot_make_zero_matches_eligible(self):
        private, managed = self.inputs()
        for side in (private, managed):
            side[1]['min_exact_match_each_language'] = '0'
            for row in side[1]['by_language'].values():
                row['matched'] = 0
        with self.assertRaises(ValueError):
            self.compare(private, managed)

    def test_equivalent_numeric_and_string_thresholds_compare_equally(self):
        private, managed = self.inputs()
        private[1]['min_exact_match_each_language'] = .9
        managed[1]['min_exact_match_each_language'] = '0.90'
        result = self.compare(private, managed)
        self.assertEqual(result['status'], 'lower_measured_cost_private')
        self.assertEqual(result['minimum_exact_match_each_language'], '0.9')

    def test_genuinely_different_thresholds_are_still_rejected(self):
        for left, right in (('.9', '.8'), ('.9000000000000000000000000000001', '.9')):
            with self.subTest(left=left, right=right):
                private, managed = self.inputs()
                private[1]['min_exact_match_each_language'] = left
                managed[1]['min_exact_match_each_language'] = right
                with self.assertRaises(ValueError):
                    self.compare(private, managed)

    def test_valid_integer_summary_remains_eligible(self):
        private, managed = self.inputs()
        self.assertEqual(self.compare(private, managed)['status'], 'lower_measured_cost_private')

    def test_high_precision_operator_criteria_remain_distinct_in_digest(self):
        example = compiler_fixture.EvidenceCompilerTests('test_empty_and_valid_expected_tracks')
        example.setUp()
        self.addCleanup(example.doCleanups)
        session, quality = example.hardware_and_quality()
        quality['min_exact_match_each_language'] = '.1'
        example.save('private_session', session)
        example.save('private_quality', quality)
        example.args.minimum_english = '.9'
        first = build(example.args).checks['Bilingual model quality'].sha256
        example.args.minimum_english = '.9000000000000000000000000000001'
        second = build(example.args).checks['Bilingual model quality'].sha256
        self.assertNotEqual(first, second)

    def test_cli_invalid_counts_return_two_without_private_values(self):
        with tempfile.TemporaryDirectory() as directory:
            private, managed = self.inputs()
            private[1]['by_language']['ar']['matched'] = 'PRIVATE'
            command = ['compare_hosting', '--max-p95-first-delta-ms', '500', '--min-throughput', '1']
            for index, (name, value) in enumerate(zip(
                    ('private-session', 'private-quality', 'managed-session', 'managed-quality'),
                    [*private, *managed])):
                path = Path(directory) / f'{index}.json'
                path.write_text(json.dumps(value), encoding='utf-8')
                command += ['--' + name, str(path)]
            output = io.StringIO()
            with patch('sys.argv', command), redirect_stdout(io.StringIO()), redirect_stderr(output):
                with self.assertRaises(SystemExit) as error:
                    main()
                self.assertEqual(error.exception.code, 2)
            self.assertNotIn('PRIVATE', output.getvalue())


if __name__ == '__main__':
    unittest.main()
