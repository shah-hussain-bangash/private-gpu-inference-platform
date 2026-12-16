"""Elapsed/rate/latency consistency fixtures; no actual model or billed workload."""

from contextlib import redirect_stdout, redirect_stderr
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
        profile['elapsed_seconds'] = 10
    return session, quality


class LoadPerformanceConsistencyTests(unittest.TestCase):
    def review(self, private, managed):
        return compare(*private, *managed, max_p95='500', min_throughput='1')

    def test_reported_rate_must_match_count_and_duration_in_each_profile(self):
        for index in (0, 1):
            with self.subTest(profile=index):
                private, managed = example('private'), example('managed')
                private[0]['profiles'][index]['successful_requests_per_second'] = 1000
                with self.assertRaises(ValueError):
                    self.review(private, managed)

    def test_reported_duration_cannot_hide_a_rate_discrepancy(self):
        private, managed = example('private'), example('managed')
        private[0]['profiles'][1]['elapsed_seconds'] = 1
        with self.assertRaises(ValueError):
            self.review(private, managed)

    def test_missing_duration_is_not_assumed_consistent(self):
        private, managed = example('private'), example('managed')
        del managed[0]['profiles'][0]['elapsed_seconds']
        with self.assertRaises(ValueError):
            self.review(private, managed)

    def test_invalid_durations_are_rejected(self):
        for value in (0, -1, True, 'NaN', 'Infinity', None, 'PRIVATE'):
            with self.subTest(value=value):
                private, managed = example('private'), example('managed')
                private[0]['profiles'][1]['elapsed_seconds'] = value
                with self.assertRaises(ValueError):
                    self.review(private, managed)

    def test_rounding_bounds_accept_a_valid_capture_not_an_arbitrary_tolerance(self):
        private, managed = example('private'), example('managed')
        for side in (private, managed):
            for profile in side[0]['profiles']:
                profile.update(requests=8, elapsed_seconds=.1306, successful_requests_per_second=61.252,
                               p95_time_to_first_delta_ms=17.274, p95_completion_ms=17.693,
                               outcomes={'completed': 8},
                               exact_match={lang: {'attempted': 4, 'matched': 4} for lang in ('en', 'ar')})
        self.assertEqual(self.review(private, managed)['status'], 'lower_measured_cost_private')
        private[0]['profiles'][1]['successful_requests_per_second'] = 61.5
        with self.assertRaises(ValueError):
            self.review(private, managed)

    def test_different_coherent_endpoint_durations_remain_comparable(self):
        private, managed = example('private'), example('managed')
        for profile in managed[0]['profiles']:
            profile.update(elapsed_seconds=5, successful_requests_per_second=4)
        self.assertEqual(self.review(private, managed)['status'], 'lower_measured_cost_private')

    def test_zero_completed_requests_require_zero_rate(self):
        private, managed = example('private'), example('managed')
        profile = private[0]['profiles'][1]
        profile.update(outcomes={'client_timeout': 20}, successful_requests_per_second=0,
                       p95_time_to_first_delta_ms=None,
                       exact_match={lang: {'attempted': 10, 'matched': 0} for lang in ('en', 'ar')})
        self.assertEqual(self.review(private, managed)['status'], 'only_managed_meets_thresholds')
        profile['successful_requests_per_second'] = .001
        with self.assertRaises(ValueError):
            self.review(private, managed)

    def test_latency_cannot_exceed_duration_or_reverse_delta_completion_order(self):
        for mode in ('duration', 'order', 'joint_rounding'):
            with self.subTest(mode=mode):
                private, managed = example('private'), example('managed')
                profile = private[0]['profiles'][1]
                if mode == 'duration':
                    profile['p95_time_to_first_delta_ms'] = 11000
                elif mode == 'order':
                    profile['p95_completion_ms'] = 200
                else:
                    profile.update(requests=8, elapsed_seconds=.1306, successful_requests_per_second=61.252,
                                   p95_time_to_first_delta_ms=130.65, p95_completion_ms=130.65,
                                   outcomes={'completed': 8},
                                   exact_match={lang: {'attempted': 4, 'matched': 4} for lang in ('en', 'ar')})
                with self.assertRaises(ValueError):
                    self.review(private, managed)

    def test_advisory_capacity_refuses_contradictory_performance(self):
        fixture = compiler_fixture.EvidenceCompilerTests('test_empty_and_valid_expected_tracks')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        session, quality = fixture.hardware_and_quality()
        for profile in session['profiles']:
            profile['elapsed_seconds'] = 4
            profile['successful_requests_per_second'] = 2
        session['profiles'][1]['successful_requests_per_second'] = 50
        fixture.save('private_session', session)
        fixture.save('private_quality', quality)
        with self.assertRaises(ValueError):
            build(fixture.args)

    def test_cli_marks_contradictory_metrics_invalid(self):
        with tempfile.TemporaryDirectory() as directory:
            private, managed = example('private'), example('managed')
            private[0]['profiles'][1]['successful_requests_per_second'] = 1000
            command = ['compare_hosting', '--max-p95-first-delta-ms', '500', '--min-throughput', '1']
            for index, (option, value) in enumerate(zip(
                    ('private-session', 'private-quality', 'managed-session', 'managed-quality'),
                    [*private, *managed])):
                path = Path(directory) / f'{index}.json'
                path.write_text(json.dumps(value), encoding='utf-8')
                command += ['--' + option, str(path)]
            output = io.StringIO()
            with patch('sys.argv', command), redirect_stdout(io.StringIO()), redirect_stderr(output):
                with self.assertRaises(SystemExit) as error:
                    main()
                self.assertEqual(error.exception.code, 2)
            self.assertNotIn(str(directory), output.getvalue())


if __name__ == '__main__':
    unittest.main()
