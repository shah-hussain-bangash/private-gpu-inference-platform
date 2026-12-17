"""Six authored cases, mock HTTP and no real endpoint/model/held-out input."""
import asyncio
from contextlib import redirect_stdout
import io
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from rehearsal import quality_cycle as cycle, workload_smoke as smoke

CASES = [dict(id=f'{lang}-{i}', language=lang, category=category, prompt=f'PRIVATE-prompt-{lang}-{i}',
              expected='46') for lang in ('en', 'ar')
         for i, category in enumerate(('citation', 'extraction', 'abstention'))]


class WorkloadFailureAccountingTests(unittest.IsolatedAsyncioTestCase):
    async def collect(self, first=None):
        calls = []
        self.last_calls = calls
        def handler(request):
            calls.append(request)
            if len(calls) == 1 and first is not None:
                if isinstance(first, BaseException):
                    raise first
                return first
            return httpx.Response(200, json={'result': '46'},
                                  headers={'X-Request-ID': str(len(calls)), 'X-Model-Revision': 'stable'})
        with patch.object(smoke, 'load_dataset', return_value=('authored', 'a' * 64, CASES)):
            async with httpx.AsyncClient(base_url='http://mock', transport=httpx.MockTransport(handler)) as client:
                result = await smoke.run_workload(client)
        return result, calls

    async def test_transport_failure_retains_attempt_and_continues_without_retry(self):
        result, calls = await self.collect(httpx.ConnectError('PRIVATE-error'))
        self.assertEqual(len(calls), 6)
        self.assertEqual([row['case'] for row in result['requests']], [case['id'] for case in CASES])
        self.assertEqual(result.get('attempted'), 6)
        self.assertEqual(result.get('completed'), 5)
        self.assertEqual(result.get('outcomes'), {'transport_error': 1, 'completed': 5})
        self.assertEqual(result['exact_matches'], 5)
        self.assertIsNone(result['requests'][0]['http_status'])
        self.assertNotIn('PRIVATE', json.dumps(result))

    async def test_malformed_success_responses_remain_failed_and_do_not_abort(self):
        for raw in ('broken', '[]', '{"result":4}', '{"result":null}',
                    '{"result":"wrong","result":"46"}', '{"result":"46","extra":NaN}'):
            with self.subTest(raw=raw):
                result, calls = await self.collect(httpx.Response(200, text=raw))
                self.assertEqual(len(calls), 6)
                self.assertEqual(result['requests'][0].get('outcome'), 'invalid_response')
                self.assertFalse(result['requests'][0]['exact_match'])
                self.assertEqual(result.get('completed'), 5)

    async def test_http_failure_is_retained_without_parsing_body(self):
        result, _ = await self.collect(httpx.Response(503, text='PRIVATE-error'))
        self.assertEqual(result['requests'][0].get('outcome'), 'http_error')
        self.assertEqual(result['requests'][0]['http_status'], 503)
        self.assertNotIn('PRIVATE', json.dumps(result))

    async def test_wrong_answer_is_completed_but_not_correct(self):
        result, _ = await self.collect(httpx.Response(200, json={'result': 'wrong'}))
        self.assertEqual(result.get('completed'), 6)
        self.assertEqual(result['exact_matches'], 5)
        self.assertEqual(result['requests'][0].get('outcome'), 'completed')

    async def test_all_correct_fixture_remains_eligible(self):
        result, _ = await self.collect()
        self.assertEqual(result.get('outcomes'), {'completed': 6})
        self.assertTrue(cycle.score(result, dict(en='1', ar='1'))['passed'])

    async def test_low_floor_cannot_hide_transport_or_invalid_response(self):
        for first in (httpx.ReadTimeout('PRIVATE'), httpx.Response(200, text='broken')):
            with self.subTest(first=type(first).__name__):
                result, _ = await self.collect(first)
                decision = cycle.score(result, dict(en='.1', ar='.1'))
                self.assertFalse(decision['passed'])
                self.assertEqual(decision['by_language']['en']['attempted'], 3)
                self.assertEqual(decision['by_language']['en'].get('completed'), 2)

    def test_contradictory_transport_and_completion_claims_are_invalid(self):
        row = dict(language='en', http_status=None, outcome='completed', exact_match=False,
                   request_id=None, serving_revision=None)
        for changes in ({}, {'outcome': 'transport_error', 'exact_match': True},
                        {'outcome': 'transport_error', 'http_status': 200},
                        {'outcome': 'invalid_response', 'http_status': 200, 'exact_match': True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                cycle.score(dict(dataset_sha256='a' * 64, requests=[{**row, **changes}]), dict(en='1', ar='1'))

    async def test_external_cancellation_stops_without_continuing(self):
        with self.assertRaises(asyncio.CancelledError):
            await self.collect(asyncio.CancelledError())
        self.assertEqual(len(self.last_calls), 1)

    async def test_incomplete_baseline_blocks_before_release_actions(self):
        operator = MagicMock()
        operator.get = AsyncMock(return_value=httpx.Response(200, json=dict(active='stable', generation=0, canary=None, approval=None),
                                                             request=httpx.Request('GET', 'http://mock')))
        operator.post = AsyncMock()
        result, _ = await self.collect(httpx.ConnectError('PRIVATE'))
        with patch.object(cycle, 'run_workload', AsyncMock(return_value=result)):
            decision = await cycle.release(operator, object(), 'candidate', dict(en='.1', ar='.1'))
        self.assertEqual(decision['phase'], 'baseline')
        self.assertFalse(decision['passed'])
        operator.post.assert_not_awaited()

    def test_cli_prints_retained_failure_and_returns_one(self):
        result = dict(exact_matches=0, requests=[dict(outcome='transport_error')])
        output = io.StringIO()
        with patch.object(smoke, 'run', AsyncMock(return_value=result)), \
                patch('sys.argv', ['workload_smoke', '--origin', 'http://mock']), redirect_stdout(output):
            status = smoke.main()
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(output.getvalue()), result)


if __name__ == '__main__':
    unittest.main()
