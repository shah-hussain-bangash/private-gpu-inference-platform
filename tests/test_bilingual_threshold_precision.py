"""Synthetic exact-threshold decisions; no model or fresh held-out evaluation."""

from decimal import Decimal, getcontext, localcontext
import unittest
from unittest.mock import patch

from rehearsal import evaluate as evaluator
from rehearsal.release_gate import assess, score_threshold
import test_quality_evaluation as fixture


ABOVE = "0." + "8" * 28 + "9"
BELOW = "0." + "8" * 29
TINY = "1e-1000000000"


class ThresholdArithmeticTests(unittest.TestCase):
    def setUp(self):
        context = localcontext()
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)

    def score(self, minimum, *, matched=8, attempted=9):
        value = None if minimum is None else Decimal(minimum)
        return score_threshold(
            dict(attempted=attempted, completed=attempted, matched=matched), value
        )["accuracy_threshold_met"]

    def test_requirement_above_eight_ninths_is_not_rounded_down(self):
        self.assertFalse(self.score(ABOVE))

    def test_requirement_below_eight_ninths_still_passes(self):
        self.assertTrue(self.score(BELOW))

    def test_tiny_positive_floor_does_not_admit_zero_matches(self):
        self.assertFalse(self.score(TINY, matched=0))
        self.assertTrue(self.score(TINY, matched=1))

    def test_zero_unconfigured_and_empty_tally_semantics_are_preserved(self):
        self.assertTrue(self.score("0", matched=0))
        self.assertIsNone(self.score(None))
        self.assertTrue(self.score(".9", matched=0, attempted=0))

    def test_ordinary_threshold_boundaries_are_preserved(self):
        self.assertFalse(self.score(".9"))
        self.assertTrue(self.score(".9", matched=9, attempted=10))
        self.assertFalse(self.score("1", matched=9, attempted=10))
        self.assertTrue(self.score("1", matched=10, attempted=10))

    def test_low_ambient_precision_and_caller_context_are_isolated(self):
        with localcontext() as context:
            context.prec = 2
            context.clear_flags()
            before = getcontext().copy()
            result = self.score(ABOVE)
            with self.subTest(contract="decision"):
                self.assertFalse(result)
            with self.subTest(contract="precision"):
                self.assertEqual(getcontext().prec, before.prec)
            with self.subTest(contract="flags"):
                self.assertEqual(getcontext().flags, before.flags)


class BilingualThresholdDecisionTests(unittest.IsolatedAsyncioTestCase):
    async def report(self, minimum, **kwargs):
        with localcontext():
            return await fixture.QualityEvaluationTests.score(
                self, threshold=minimum, **kwargs
            )

    async def all_wrong(self, minimum):
        async def wrong(_client, case, **_kwargs):
            return case[0], "completed", 0, 0, False
        with patch.object(evaluator, "sample", wrong):
            return await self.report(minimum)

    def gate(self, report, minimum):
        with localcontext():
            return assess(
                report, dataset_path=evaluator.DATASET, revision="a" * 40,
                environment="protocol-fixture", max_output_tokens=16,
                minima=dict(en=minimum, ar=minimum),
            )

    async def test_release_checker_blocks_the_exact_upper_boundary(self):
        report = await self.report(None, wrong_id="cite-02-ar")
        self.assertEqual(report["by_language"]["ar"]["matched"], 8)
        self.assertEqual(report["by_language"]["ar"]["attempted"], 9)
        self.assertEqual(self.gate(report, ABOVE)["decision"], "block")

    async def test_evaluator_blocks_the_same_exact_upper_boundary(self):
        report = await self.report(ABOVE, wrong_id="cite-02-ar")
        self.assertEqual(report["status"], "threshold_missed")

    async def test_evaluator_lower_boundary_measurement_and_incomplete_states(self):
        below = await self.report(BELOW, wrong_id="cite-02-ar")
        self.assertEqual(below["status"], "threshold_met")
        measured = await self.report(None)
        self.assertEqual(measured["status"], "measured_only")
        incomplete = await self.report("0", failed_id="cite-02-ar")
        self.assertEqual(incomplete["status"], "incomplete_serving")

    async def test_evaluator_tiny_positive_floor_blocks_all_wrong_completed_rows(self):
        report = await self.all_wrong(TINY)
        self.assertEqual(report["by_language"]["ar"],
                         dict(attempted=9, completed=9, matched=0))
        self.assertEqual(report["status"], "threshold_missed")

    async def test_release_checker_tiny_positive_floor_blocks_all_wrong_rows(self):
        report = await self.all_wrong(None)
        self.assertEqual(self.gate(report, TINY)["decision"], "block")


if __name__ == "__main__":
    unittest.main()
