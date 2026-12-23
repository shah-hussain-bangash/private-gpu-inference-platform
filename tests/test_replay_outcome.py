"""Outcome parser controls are synthetic; original replay artifact is immutable."""
import json
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from rehearsal import replay_outcome as replay


LOG = b'FAIL: synthetic\nRan 10 tests in 0.010s\n\nFAILED (failures=17, errors=3)\n'


class ReplayOutcomeTests(unittest.TestCase):
    def test_expected_regression_stays_failure_with_no_release_authority(self):
        code, result = replay.classify(1, b'', LOG)
        self.assertEqual(code, 1)
        self.assertEqual(result['outcome'], 'expected-regressions-reproduced')
        self.assertTrue(result['baseline_still_fails'])
        self.assertEqual(result['workload_authority'], 'none')

    def test_setup_traceback_is_invalid_even_with_exit_one(self):
        code, result = replay.classify(1, b'', b'Traceback: PRIVATE source changed')
        self.assertEqual(code, 2)
        self.assertNotIn('PRIVATE', json.dumps(result))

    def test_incomplete_duplicate_and_changed_test_summaries_are_invalid(self):
        for log in (b'', LOG + LOG, LOG.replace(b'10 tests', b'1 tests'),
                    LOG.replace(b'errors=3', b'errors=10'), LOG.replace(b'errors=3', b'errors=3, skipped=1')):
            with self.subTest(log=log):
                self.assertEqual(replay.classify(1, b'', log)[0], 2)

    def test_success_and_signal_exits_cannot_masquerade_as_reproduced_failure(self):
        for code in (0, 2, -9, True):
            self.assertEqual(replay.classify(code, b'', LOG)[0], 2)

    def test_unexpected_stdout_and_oversize_output_are_invalid(self):
        self.assertEqual(replay.classify(1, b'PRIVATE', LOG)[0], 2)
        self.assertEqual(replay.classify(1, b'', b'x' * 2_000_001)[0], 2)

    def test_modified_replay_source_never_executes(self):
        with patch.object(replay, 'REPLAY_SHA256', '0' * 64), patch.object(replay.subprocess, 'run') as execute:
            self.assertEqual(replay.run()[0], 2)
            execute.assert_not_called()

    def test_bounded_child_result_is_classified_without_raw_log_output(self):
        with patch.object(replay.subprocess, 'run', return_value=SimpleNamespace(
                returncode=1, stdout=b'', stderr=LOG)) as execute:
            self.assertEqual(replay.run()[0], 1)
            self.assertEqual(execute.call_args.kwargs['timeout'], 30)

    def test_timeout_or_missing_process_cannot_look_like_expected_regression(self):
        for error in (subprocess.TimeoutExpired('PRIVATE', 30), OSError('PRIVATE')):
            with patch.object(replay.subprocess, 'run', side_effect=error):
                code, result = replay.run()
                self.assertEqual(code, 2)
                self.assertNotIn('PRIVATE', json.dumps(result))


if __name__ == '__main__':
    unittest.main()
