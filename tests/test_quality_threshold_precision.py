"""Synthetic threshold arithmetic; no inference or independent labels."""
from decimal import Decimal, getcontext, localcontext
import unittest

from rehearsal.compare_hosting import compare
from rehearsal.release_gate import score_threshold
import test_hosting_comparison as fixture


class QualityThresholdPrecisionTests(unittest.TestCase):
    def score(self, minimum, matched=8, attempted=9):
        return score_threshold(dict(attempted=attempted, completed=attempted, matched=matched),
                               Decimal(minimum))["accuracy_threshold_met"]

    def test_above_eight_ninths_is_blocked(self):
        self.assertFalse(self.score('0.' + '8' * 28 + '9'))

    def test_below_eight_ninths_passes(self):
        self.assertTrue(self.score('0.' + '8' * 29))

    def test_tiny_positive_floor_blocks_zero_matches(self):
        self.assertFalse(self.score('1e-1000000000', matched=0))
        self.assertTrue(self.score('1e-1000000000', matched=1))

    def test_declared_zero_remains_supported_for_release_categories(self):
        self.assertTrue(self.score('0', matched=0))

    def test_ordinary_threshold_boundaries(self):
        self.assertFalse(self.score('.9'))
        self.assertTrue(self.score('.9', matched=9, attempted=10))
        self.assertFalse(self.score('1', matched=9, attempted=10))
        self.assertTrue(self.score('1', matched=10, attempted=10))

    def test_callers_agree_on_high_precision_failure(self):
        private, managed = fixture.example('private', '8'), fixture.example('managed', '12')
        for side in (private, managed):
            side[1]['min_exact_match_each_language'] = '0.' + '8' * 28 + '9'
        private[1]['by_language']['ar']['matched'] = 8
        result = compare(*private, *managed, max_p95='500', min_throughput='1')
        self.assertEqual(result['status'], 'only_managed_meets_thresholds')

    def test_low_ambient_precision_does_not_change_decision(self):
        with localcontext() as context:
            context.prec = 2
            before = getcontext().copy()
            self.assertFalse(self.score('0.' + '8' * 28 + '9'))
            self.assertEqual(getcontext().prec, before.prec)
            self.assertEqual(getcontext().flags, before.flags)


if __name__ == '__main__':
    unittest.main()
