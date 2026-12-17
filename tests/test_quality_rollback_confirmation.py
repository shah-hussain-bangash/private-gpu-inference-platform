"""Authored rollback receipts/state reads; no serving process or real rollback."""
import asyncio
from copy import deepcopy
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from rehearsal import quality_cycle as cycle
import test_quality_cycle_inputs as fixture


def response(value, status=200, *, raw=None):
    request = httpx.Request('POST', 'http://mock/internal/releases/rollback')
    return httpx.Response(status, json=value, request=request) if raw is None else httpx.Response(
        status, text=raw, request=request)


class QualityRollbackConfirmationTests(unittest.IsolatedAsyncioTestCase):
    async def trial(self, *, receipt=None, observed=None, status=200, raw=None,
                    rollback_error=None, read_error=None, read_status=200):
        expected = dict(active='stable', generation=7, canary=None)
        receipt = deepcopy(expected) if receipt is None else receipt
        observed = deepcopy(expected) if observed is None else observed
        baseline, post = fixture.report(), fixture.report()
        for row in baseline['requests']:
            row['serving_revision'] = 'stable'
        for row in post['requests']:
            row['exact_match'] = False
        operator = MagicMock()
        operator.get = AsyncMock(side_effect=[response(dict(active='stable', generation=4, canary=None, approval=None)),
                                              response(dict(active='candidate', generation=6, previous='stable', canary=None, approval=None)),
                                              read_error or response(observed, read_status)])
        operator.post = AsyncMock(side_effect=[response(dict(validation=dict(passed=True, revision='candidate'),
                state=dict(active='stable', generation=5, canary=None,
                           approval=dict(passed=True, revision='candidate')))),
            response(dict(active='candidate', generation=6, previous='stable', canary=None, approval=None)), rollback_error or response(receipt, status, raw=raw)])
        with patch.object(cycle, 'run_workload', AsyncMock(side_effect=[baseline, post])):
            result = await cycle.release(operator, object(), 'candidate', dict(en='1', ar='1'))
        self.assertFalse(result['passed'])
        self.assertEqual(operator.post.await_count, 3)
        rollback = operator.post.await_args_list[-1]
        self.assertEqual(rollback.kwargs['json'], {'revision': 'stable'})
        self.assertEqual(rollback.kwargs['headers'], {'X-Release-Generation': '6'})
        return result, operator

    async def test_matching_receipt_and_independent_state_confirm_rollback(self):
        result, operator = await self.trial()
        self.assertTrue(result['rolled_back'])
        self.assertEqual(result.get('rollback_confirmation'), 'confirmed')
        self.assertEqual(operator.get.await_count, 3)

    async def test_wrong_or_missing_receipt_state_is_unconfirmed(self):
        for receipt in ({'active': 'candidate', 'generation': 7, 'canary': None},
                        {'active': 'stable', 'generation': True, 'canary': None},
                        {'active': 'stable', 'generation': 8, 'canary': None},
                        {'active': 'stable', 'generation': 7}, [], {}):
            with self.subTest(receipt=receipt):
                result, _ = await self.trial(receipt=receipt)
                self.assertFalse(result['rolled_back'])

    async def test_wrong_or_concurrent_observed_state_is_unconfirmed(self):
        for observed in ({'active': 'candidate', 'generation': 7, 'canary': None},
                         {'active': 'stable', 'generation': 8, 'canary': None},
                         {'active': 'stable', 'generation': 7, 'canary': {'revision': 'candidate'}},
                         {'active': 'stable', 'generation': True, 'canary': None}):
            with self.subTest(observed=observed):
                result, _ = await self.trial(observed=observed)
                self.assertFalse(result['rolled_back'])

    async def test_ambiguous_or_invalid_success_json_is_unconfirmed(self):
        for raw in ('{"active":"candidate","active":"stable","generation":7,"canary":null}',
                    '{"active":"stable","generation":7,"canary":null,"other":NaN}', 'broken'):
            with self.subTest(raw=raw):
                result, _ = await self.trial(raw=raw)
                self.assertFalse(result['rolled_back'])

    async def test_rejected_rollback_is_not_retried_or_confirmed(self):
        result, operator = await self.trial(status=409)
        self.assertFalse(result['rolled_back'])
        self.assertEqual(result['rollback_http_status'], 409)
        self.assertEqual(operator.get.await_count, 2)

    async def test_lost_rollback_response_returns_unconfirmed_without_retry(self):
        result, _ = await self.trial(rollback_error=httpx.ReadTimeout('PRIVATE-value'))
        self.assertFalse(result['rolled_back'])
        self.assertIsNone(result['rollback_http_status'])
        self.assertNotIn('PRIVATE-value', str(result))

    async def test_unavailable_state_read_does_not_confirm_rollback(self):
        result, _ = await self.trial(read_error=httpx.ConnectError('PRIVATE-value'))
        self.assertFalse(result['rolled_back'])
        self.assertEqual(result['rollback_http_status'], 200)
        self.assertNotIn('PRIVATE-value', str(result))

    async def test_failed_state_read_does_not_confirm_rollback(self):
        result, _ = await self.trial(read_status=503)
        self.assertFalse(result['rolled_back'])
        self.assertEqual(result['rollback_http_status'], 200)

    async def test_external_cancellation_propagates(self):
        with self.assertRaises(asyncio.CancelledError):
            await self.trial(rollback_error=asyncio.CancelledError())

    async def test_empty_success_response_does_not_confirm_rollback(self):
        result, _ = await self.trial(status=204, raw='')
        self.assertFalse(result['rolled_back'])


if __name__ == '__main__':
    unittest.main()
