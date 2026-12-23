"""Authored cycle rows and mocked command entry; no network/model evaluation."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

import httpx
from unittest.mock import AsyncMock, MagicMock, patch

from rehearsal import quality_cycle as cycle

ABOVE = '0.' + '8' * 28 + '9'


def report():
    return dict(dataset_sha256='a' * 64, requests=[
        dict(language=lang, category='citation', exact_match=True,
             http_status=200, request_id=f'{lang}-{i}', serving_revision='candidate')
        for lang in ('en', 'ar') for i in range(9)])


class QualityCycleInputTests(unittest.IsolatedAsyncioTestCase):
    def grade(self, value, minima=None, **kwargs):
        return cycle.score(value, dict(en='1', ar='1') if minima is None else minima, **kwargs)

    def test_unconfigured_language_cannot_hide_failed_request(self):
        value = report()
        value['requests'].append(dict(value['requests'][0], language='fr', http_status=503, exact_match=False))
        with self.assertRaises(ValueError):
            self.grade(value)

    def test_both_language_criteria_are_required_and_positive(self):
        for minima in ({}, {'en': '1'}, {'en': '1', 'ar': '1', 'fr': '1'},
                       {'en': '0', 'ar': '1'}, {'en': True, 'ar': '1'}):
            with self.subTest(minima=minima), self.assertRaises(ValueError):
                self.grade(report(), minima)

    def test_exact_match_is_boolean_and_cannot_claim_failed_http_success(self):
        for changes in ({'exact_match': 1}, {'exact_match': .5}, {'exact_match': 'true'},
                        {'exact_match': True, 'http_status': 503}, {'http_status': 200.0}):
            value = report(); value['requests'][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.grade(value)

    def test_unknown_category_or_malformed_identity_is_rejected(self):
        for changes in ({'category': 'other'}, {'request_id': []}, {'serving_revision': 7}):
            value = report(); value['requests'][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.grade(value)
        with self.assertRaises(ValueError):
            self.grade(report(), category_minima={'other': '1'})

    def test_missing_or_malformed_request_collection_is_rejected(self):
        for value in ({}, {'requests': {}}, {'requests': [None]}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.grade(value)

    def test_valid_failure_and_missing_receipt_stay_failed(self):
        for changes in ({'exact_match': False, 'http_status': 503}, {'request_id': None},
                        {'serving_revision': None}):
            value = report(); value['requests'][0].update(changes)
            self.assertFalse(self.grade(value)['passed'])
        self.assertFalse(self.grade(dict(dataset_sha256='a' * 64, requests=[]))['passed'])
        self.assertTrue(self.grade(report())['passed'])

    async def release_case(self, malformed_baseline=False):
        baseline, post = report(), report()
        for row in baseline['requests']:
            row['serving_revision'] = 'stable'
        target = baseline if malformed_baseline else post
        target['requests'].append(dict(target['requests'][0], language='fr', http_status=503, exact_match=False))
        def response(value):
            return httpx.Response(200, json=value, request=httpx.Request('POST', 'http://mock'))
        operator = MagicMock()
        operator.get = AsyncMock(side_effect=[response(dict(active='stable', generation=4, canary=None, approval=None)),
                                              response(dict(active='candidate', generation=6, previous='stable', canary=None, approval=None)),
                                              response(dict(active='stable', generation=7, canary=None))])
        operator.post = AsyncMock(side_effect=[response(dict(validation=dict(passed=True, revision='candidate'),
                state=dict(active='stable', generation=5, canary=None,
                           approval=dict(passed=True, revision='candidate')))),
                                               response(dict(active='candidate', generation=6, previous='stable', canary=None, approval=None)),
                                              response(dict(active='stable', generation=7, canary=None))])
        with patch.object(cycle, 'run_workload', AsyncMock(side_effect=[baseline, post])):
            if malformed_baseline:
                with self.assertRaises(ValueError):
                    await cycle.release(operator, object(), 'candidate', dict(en='1', ar='1'))
                operator.post.assert_not_awaited()
            else:
                result = await cycle.release(operator, object(), 'candidate', dict(en='1', ar='1'))
                self.assertFalse(result['passed'])
                self.assertTrue(result['rolled_back'])
                rollback = operator.post.await_args_list[-1]
                self.assertEqual(rollback.args[0], '/internal/releases/rollback')
                self.assertEqual(rollback.kwargs['json'], dict(revision='stable'))
                self.assertEqual(rollback.kwargs['headers'], {'X-Release-Generation': '6'})

    async def test_malformed_baseline_cannot_start_release_actions(self):
        await self.release_case(malformed_baseline=True)

    async def test_malformed_post_promotion_evidence_rolls_back_prior_revision(self):
        await self.release_case()

    async def command(self, minimum):
        value = report()
        for language in ('en', 'ar'):
            next(row for row in value['requests'] if row['language'] == language)['exact_match'] = False
        args = SimpleNamespace(origin='http://127.0.0.1:8000', fixture=True, minimum_en=minimum,
                               minimum_ar=minimum, candidate=None, minimum_citation=None,
                               minimum_extraction=None, minimum_abstention=None)
        client = MagicMock()
        client.__aenter__ = AsyncMock(return_value=object())
        client.__aexit__ = AsyncMock(return_value=False)
        with patch.object(cycle.httpx, 'AsyncClient', return_value=client), \
                patch.object(cycle, 'run_workload', AsyncMock(return_value=deepcopy(value))), \
                patch.dict(cycle.os.environ, {'LOCAL_GATEWAY_TOKEN': 'authored-test'}):
            return await cycle.run(args)

    async def test_command_preserves_decimal_floor_before_scoring(self):
        result = await self.command(ABOVE)
        self.assertFalse(result['passed'])
        self.assertEqual(result['by_language']['ar']['minimum_exact_match'], ABOVE)

    async def test_command_tiny_positive_floor_is_not_rounded_to_zero(self):
        result = await self.command('1e-1000000000')
        self.assertTrue(result['passed'])
        self.assertEqual(result['by_language']['ar']['minimum_exact_match'], '1E-1000000000')


if __name__ == '__main__':
    unittest.main()
