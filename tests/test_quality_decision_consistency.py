"""Offline mock responses and authored cycle rows; no model or held-out run."""
from decimal import Decimal
import unittest
from unittest.mock import patch

from rehearsal import evaluate as evaluator
from rehearsal.quality_cycle import score
from rehearsal.release_gate import assess
import test_quality_evaluation as fixture

ABOVE = '0.' + '8' * 28 + '9'
BELOW = '0.' + '8' * 29


class QualityDecisionConsistencyTests(unittest.IsolatedAsyncioTestCase):
    async def report(self, threshold, **kwargs):
        return await fixture.QualityEvaluationTests.score(self, threshold=threshold, **kwargs)

    def cycle(self, minimum, *, all_wrong=False, allow_mixed=False, category_minima=None):
        rows = [dict(language=lang, category='citation', exact_match=(i != 0 and not all_wrong),
                     http_status=200, request_id=f'{lang}-{i}', serving_revision='candidate')
                for lang in ('en', 'ar') for i in range(9)]
        return score(dict(dataset_sha256='a' * 64, requests=rows),
                     dict(en=minimum, ar=minimum), allow_mixed=allow_mixed,
                     category_minima=category_minima)

    async def test_evaluator_and_release_checker_agree_above_eight_ninths(self):
        report = await self.report(ABOVE, wrong_id='cite-02-ar')
        decision = assess(report, dataset_path=evaluator.DATASET, revision='a' * 40,
                          environment='protocol-fixture', max_output_tokens=16,
                          minima=dict(en=ABOVE, ar=ABOVE))
        self.assertEqual(decision['decision'], 'block')
        self.assertEqual(report['status'], 'threshold_missed')

    async def test_evaluator_below_boundary_still_passes(self):
        self.assertEqual((await self.report(BELOW, wrong_id='cite-02-ar'))['status'], 'threshold_met')

    async def test_evaluator_tiny_floor_blocks_all_wrong_completed_responses(self):
        async def wrong(client, case, **kwargs):
            return case[0], 'completed', 0, 0, False
        with patch.object(evaluator, 'sample', wrong):
            report = await self.report('1e-1000000000')
        self.assertEqual(report['status'], 'threshold_missed')
        self.assertEqual(report['by_language']['ar']['completed'], 9)

    async def test_incomplete_and_measured_only_statuses_remain_distinct(self):
        self.assertEqual((await self.report('0', failed_id='cite-02-ar'))['status'], 'incomplete_serving')
        self.assertEqual((await self.report(None))['status'], 'measured_only')

    def test_cycle_above_boundary_blocks_including_revision_scores(self):
        result = self.cycle(ABOVE, allow_mixed=True)
        self.assertFalse(result['passed'])
        self.assertFalse(result['by_revision']['candidate']['ar']['passed'])

    def test_cycle_tiny_positive_floor_blocks_all_wrong(self):
        self.assertFalse(self.cycle('1e-1000000000', all_wrong=True)['passed'])

    def test_cycle_category_floor_blocks_but_below_boundary_remains_allowed(self):
        self.assertTrue(self.cycle(BELOW)['passed'])
        self.assertFalse(self.cycle('.8', category_minima={'citation': ABOVE})['passed'])

    def test_cycle_retains_exact_criterion_beside_legacy_display_number(self):
        row = self.cycle(ABOVE)['by_language']['ar']
        self.assertEqual(row.get('minimum_exact_match'), str(Decimal(ABOVE)))
        self.assertIsInstance(row['minimum'], float)


if __name__ == '__main__':
    unittest.main()
