"""Authored controller receipts and workload summaries; no actual release or model."""
import asyncio
from copy import deepcopy
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from rehearsal import quality_cycle as cycle
from test_quality_cycle_inputs import report


def response(value, status=200, raw=None):
    request = httpx.Request('GET', 'http://mock')
    return httpx.Response(status, json=value, request=request) if raw is None else httpx.Response(
        status, text=raw, request=request)


class ReleaseControlReceiptTests(unittest.IsolatedAsyncioTestCase):
    async def trial(self, *, initial_change=None, validation_change=None, promotion_change=None,
                    observed_change=None, validation_raw=None, promotion_raw=None,
                    validation_status=200, promotion_error=None, observed_error=None,
                    wrong_post=False, revalidation=False):
        initial = dict(active='stable', generation=4, canary=None, approval=None)
        if revalidation:
            initial['approval'] = dict(passed=True, revision='candidate', fingerprint='old')
        initial.update(initial_change or {})
        validated_generation = 6 if revalidation else 5
        detail = dict(passed=validation_status == 200, revision='candidate', fingerprint='authored')
        validation = dict(validation=deepcopy(detail), state=dict(active='stable', generation=validated_generation,
            canary=None, approval=deepcopy(detail) if validation_status == 200 else None))
        if validation_change:
            validation_change(validation)
        promoted = dict(active='candidate', generation=validated_generation+1, previous='stable', canary=None, approval=None)
        observed = deepcopy(promoted); observed.update(observed_change or {})
        promoted.update(promotion_change or {})
        restored = dict(active='stable', generation=validated_generation+2, canary=None, approval=None, previous=None)
        self.operator = MagicMock()
        self.operator.get = AsyncMock(side_effect=[response(initial), observed_error or response(observed), response(restored)])
        self.operator.post = AsyncMock(side_effect=[response(validation, validation_status, validation_raw),
            promotion_error or response(promoted, raw=promotion_raw), response(restored)])
        baseline, post = report(), report()
        for row in baseline['requests']: row['serving_revision'] = 'stable'
        if wrong_post:
            for row in post['requests']: row['exact_match'] = False
        with patch.object(cycle, 'run_workload', AsyncMock(side_effect=[baseline, post])) as collect:
            self.collect = collect
            return await cycle.release(self.operator, object(), 'candidate', dict(en='1', ar='1'))

    async def test_matching_validation_promotion_and_state_read_allow_probe(self):
        result = await self.trial()
        self.assertTrue(result['passed'])
        self.assertEqual(result['generation'], 6)
        self.assertEqual(self.operator.get.await_count, 2)
        self.assertEqual(self.collect.await_count, 2)

    async def test_initial_state_requires_integer_generation_and_unmixed_route(self):
        for change in ({'generation': True}, {'generation': 4.0}, {'generation': '4'},
                       {'active': None}, {'canary': {'revision': 'other'}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                await self.trial(initial_change=change)
            self.operator.post.assert_not_awaited()

    async def test_false_numeric_or_missing_validation_approval_cannot_promote(self):
        for value in (False, 1, None):
            def change(payload): payload['validation']['passed'] = value
            with self.subTest(value=value):
                result = await self.trial(validation_change=change)
                self.assertFalse(result['passed'])
                self.assertEqual(result['phase'], 'candidate')
                self.assertEqual(self.operator.post.await_count, 1)

    async def test_validation_approval_must_match_requested_revision_and_saved_detail(self):
        for field, value in (('revision', 'other'), ('fingerprint', 'different'), ('passed', 1)):
            def change(payload): payload['state']['approval'][field] = value
            with self.subTest(field=field):
                result = await self.trial(validation_change=change)
                self.assertFalse(result['passed'])
                self.assertEqual(self.operator.post.await_count, 1)

    async def test_validation_state_cannot_change_route_or_invent_generation(self):
        for changes in ({'active': 'other'}, {'generation': 99}, {'generation': True},
                        {'canary': {'revision': 'candidate'}}):
            def change(payload): payload['state'].update(changes)
            with self.subTest(changes=changes):
                result = await self.trial(validation_change=change)
                self.assertFalse(result['passed'])
                self.assertEqual(self.operator.post.await_count, 1)

    async def test_ambiguous_validation_success_is_refused_without_echoing_content(self):
        for raw in ('{"state":{"generation":5},"validation":{"passed":false,"passed":true}}',
                    '{"PRIVATE":NaN}', 'broken'):
            with self.subTest(raw=raw):
                result = await self.trial(validation_raw=raw)
                self.assertFalse(result['passed'])
                self.assertEqual(self.operator.post.await_count, 1)
                self.assertNotIn('PRIVATE', str(result))

    async def test_promotion_receipt_must_restore_expected_control_relationships(self):
        for change in ({'active': 'other'}, {'generation': True}, {'generation': 99},
                       {'previous': 'other'}, {'canary': {'revision': 'other'}}, {'approval': {'passed': True}}):
            with self.subTest(change=change):
                result = await self.trial(promotion_change=change)
                self.assertFalse(result['passed'])
                self.assertEqual(result['phase'], 'promotion')
                self.assertTrue(result['state_requires_inspection'])
                self.assertEqual(self.operator.post.await_count, 2)
                self.assertEqual(self.collect.await_count, 1)

    async def test_independent_state_mismatch_or_unavailability_blocks_probe(self):
        for change in ({'active': 'other'}, {'generation': 7}, {'canary': {'revision': 'other'}}):
            with self.subTest(change=change):
                result = await self.trial(observed_change=change)
                self.assertFalse(result['passed'])
                self.assertEqual(self.collect.await_count, 1)
        result = await self.trial(observed_error=httpx.ConnectError('PRIVATE'))
        self.assertFalse(result['passed'])
        self.assertNotIn('PRIVATE', str(result))
        with self.assertRaises(asyncio.CancelledError):
            await self.trial(observed_error=asyncio.CancelledError())
        self.assertEqual(self.operator.post.await_count, 2)

    async def test_lost_or_malformed_promotion_response_is_not_retried(self):
        for kwargs in (dict(promotion_raw='broken'), dict(promotion_error=httpx.ReadTimeout('PRIVATE'))):
            with self.subTest(kwargs=list(kwargs)):
                result = await self.trial(**kwargs)
                self.assertFalse(result['passed'])
                self.assertTrue(result['state_requires_inspection'])
                self.assertEqual(self.operator.post.await_count, 2)
                self.assertEqual(self.collect.await_count, 1)
                self.assertNotIn('PRIVATE', str(result))

    async def test_failed_probe_rolls_back_only_after_confirmed_promotion(self):
        result = await self.trial(wrong_post=True)
        self.assertFalse(result['passed'])
        self.assertTrue(result['rolled_back'])
        self.assertEqual(self.operator.get.await_count, 3)
        self.assertEqual(self.operator.post.await_args.kwargs['headers'], {'X-Release-Generation': '6'})

    async def test_revalidation_accepts_approval_revocation_generation(self):
        result = await self.trial(revalidation=True)
        self.assertTrue(result['passed'])
        self.assertEqual(result['generation'], 7)
        self.assertEqual(self.operator.post.await_args.kwargs['headers'], {'X-Release-Generation': '6'})

    async def test_explicit_failed_validation_stays_blocked(self):
        result = await self.trial(validation_status=422)
        self.assertFalse(result['passed'])
        self.assertEqual(result['phase'], 'candidate')
        self.assertEqual(self.operator.post.await_count, 1)


if __name__ == '__main__':
    unittest.main()
