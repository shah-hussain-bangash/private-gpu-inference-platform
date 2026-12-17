"""Synthetic deadline/cancellation accounting; no processes or model startup."""

import asyncio
import json
import unittest

import httpx

from platform_local.recovery import observe_recovery
import test_recovery_correctness as correctness_fixture


class RecoveryDeadlineTests(unittest.IsolatedAsyncioTestCase):
    async def drill(self, answers, *, outage=True, block_health=False, raise_timeout=False):
        self.entered = asyncio.Event()
        self.messages = []
        self.checkpoints = []
        self.calls = 0
        readiness = 0

        async def handler(request):
            nonlocal readiness
            if request.url.path == '/healthz':
                if raise_timeout:
                    raise TimeoutError('synthetic unrelated timeout')
                if block_health:
                    await asyncio.Event().wait()
                return httpx.Response(200)
            if request.url.path == '/readyz':
                readiness += 1
                return httpx.Response(503 if outage and readiness == 2 else 200)
            answer = answers[min(self.calls, len(answers) - 1)]
            self.calls += 1
            if answer is None:
                self.entered.set()
                await asyncio.Event().wait()
            events = 'data: ' + json.dumps({'type': 'delta', 'delta': answer}) + '\n\n'
            return httpx.Response(200, headers={'content-type': 'text/event-stream'},
                                  text=events + 'data: {"type":"completed"}\n\n')

        async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.MockTransport(handler)) as client:
            return await observe_recovery(
                client, label='synthetic-deadline', timeout=.04, interval=.001,
                announce=self.messages.append, on_checkpoint=self.checkpoints.append,
            )

    def assert_no_recovery(self, result):
        self.assertTrue(result['deadline_exceeded'])
        self.assertIsNone(result['observed_unready_to_success_seconds'])
        self.assertNotIn('post_outage_inference_completed', self.checkpoints)

    async def test_baseline_inflight_at_deadline_is_recorded(self):
        result = await self.drill([None])
        self.assertEqual(result['baseline_probe_outcome'], 'observer_deadline')
        self.assertIsNone(result['baseline_probe_exact_match'])
        self.assertEqual(result['status'], 'baseline_failed')
        self.assertEqual(self.messages, [])
        self.assertEqual(self.checkpoints, [])
        self.assert_no_recovery(result)

    async def test_post_outage_inflight_attempt_is_counted(self):
        result = await self.drill(['approved', None])
        self.assertEqual(result['recovery_probe_attempts'], 1)
        self.assertEqual(result['recovery_probe_outcomes'], {'observer_deadline': 1})
        self.assertEqual(result['recovery_probe_outcome'], 'observer_deadline')
        self.assertIsNone(result['recovery_probe_exact_match'])
        self.assertEqual(result['status'], 'recovery_not_observed')
        self.assert_no_recovery(result)

    async def test_wrong_answer_and_inflight_attempt_are_both_retained(self):
        result = await self.drill(['approved', 'PRIVATE-WRONG', None])
        self.assertEqual(result['recovery_probe_attempts'], 2)
        self.assertEqual(result['recovery_probe_outcomes'], {'completed': 1, 'observer_deadline': 1})
        self.assertEqual(result['recovery_probe_inexact_completions'], 1)
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assert_no_recovery(result)

    async def test_health_poll_deadline_does_not_invent_an_inference_attempt(self):
        result = await self.drill([], block_health=True)
        self.assertEqual(self.calls, 0)
        self.assertIsNone(result['baseline_probe_outcome'])
        self.assertEqual(result['recovery_probe_attempts'], 0)
        self.assertEqual(result['recovery_probe_outcomes'], {})
        self.assert_no_recovery(result)

    async def test_waiting_for_outage_does_not_invent_a_recovery_attempt(self):
        result = await self.drill(['approved'], outage=False)
        self.assertTrue(result['baseline_probe_exact_match'])
        self.assertEqual(result['status'], 'outage_not_observed')
        self.assertEqual(result['recovery_probe_attempts'], 0)
        self.assertEqual(result['recovery_probe_outcomes'], {})
        self.assert_no_recovery(result)

    async def test_successful_observation_does_not_report_a_deadline(self):
        result = await self.drill(['approved'])
        self.assertEqual(result['status'], 'recovered')
        self.assertFalse(result['deadline_exceeded'])
        self.assertEqual(result['recovery_probe_attempts'], 1)
        self.assertEqual(result['recovery_probe_outcomes'], {'completed': 1})

    async def test_external_cancellation_propagates(self):
        task = asyncio.create_task(self.drill([None]))
        # Yield until drill has entered its mock request, then cancel before its own deadline.
        while not hasattr(self, 'entered'):
            await asyncio.sleep(0)
        await asyncio.wait_for(self.entered.wait(), timeout=1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(self.messages, [])
        self.assertEqual(self.checkpoints, [])

    async def test_unrelated_timeout_is_not_misreported_as_observer_deadline(self):
        with self.assertRaises(TimeoutError):
            await self.drill([], raise_timeout=True)


class RecoveryDeadlineReviewTests(unittest.TestCase):
    def setUp(self):
        self.fixture = correctness_fixture.RecoveryReviewTests(
            'test_complete_correct_baseline_and_recovery_pass_scoped_review')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_deadline_or_ambiguous_flag_cannot_hide_behind_recovered_status(self):
        for flag in (True, 0, None, 'false'):
            with self.subTest(flag=flag):
                self.fixture.report['deadline_exceeded'] = flag
                self.assertEqual(self.fixture.status(), 'failed')

    def test_explicit_false_deadline_passes_with_correct_recovery_evidence(self):
        self.fixture.report['deadline_exceeded'] = False
        self.assertEqual(self.fixture.status(), 'passed')


if __name__ == '__main__':
    unittest.main()
