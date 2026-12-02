import asyncio
import unittest
from unittest.mock import patch

import httpx

from rehearsal.rollout_probe import sample_worker_probe, summarize


def pair(started, completed, english, arabic):
    return {
        "started": started, "completed": completed,
        "requests": [{"outcome": outcome, "exact_match": exact} for outcome, exact in (english, arabic)],
    }


class RolloutProbeTests(unittest.TestCase):
    def test_counts_transport_and_wrong_answers_separately(self):
        correct = ("completed", True)
        wrong = ("completed", False)
        failed = ("client_timeout", False)
        values = [
            pair(0, 1, correct, correct),
            pair(1, 2, correct, wrong),
            pair(2, 4, failed, correct),
            pair(4, 6, correct, correct),
            pair(6, 7, correct, correct),
        ]
        report = summarize({"rollback_requested": 5}, values)
        self.assertEqual(report["request_outcomes"], {"completed": 9, "client_timeout": 1})
        self.assertEqual(report["incomplete_pairs"], 1)
        self.assertEqual(report["incorrect_pairs"], 1)
        self.assertEqual(report["correct_pairs"], 3)
        self.assertEqual(report["rollback_marker_to_correct_pair_seconds"], 2)
        self.assertIsNone(summarize({"rollback_requested": 8}, values)["rollback_marker_to_correct_pair_seconds"])
        isolated = summarize({"candidate_rejected": 5}, values)
        self.assertEqual(isolated["sample_pairs"], 5)
        self.assertIsNone(isolated["rollback_marker_to_correct_pair_seconds"])


FIXTURE = ("en", "synthetic probe", "expected")
HEADERS = {"Content-Type": "text/event-stream"}
DELTA = b'data: {"type":"delta","delta":"expected"}\n\n'
COMPLETED = b'data: {"type":"completed"}\n\n'


class PartialStream(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield DELTA
        raise httpx.ReadTimeout("synthetic stream timeout")


class WorkerRetryTests(unittest.IsolatedAsyncioTestCase):
    async def sample(self, handler):
        async with httpx.AsyncClient(base_url="http://fixture", transport=httpx.MockTransport(handler)) as client:
            with patch("rehearsal.rollout_probe.RETRY_DELAY_SECONDS", 0):
                return await sample_worker_probe(client, FIXTURE)

    async def test_recovers_once_from_a_pre_output_failure(self):
        replies = iter([httpx.Response(503), httpx.Response(200, headers=HEADERS, content=DELTA + COMPLETED)])
        attempts = await self.sample(lambda _: next(replies))
        self.assertEqual([row["outcome"] for row in attempts], ["http_503", "completed"])
        self.assertTrue(attempts[1]["exact_match"])
        self.assertEqual([row["delta_seen"] for row in attempts], [False, True])

    async def test_preserves_partial_output_and_skips_nontransient_failures(self):
        replies = (
            (httpx.Response(200, headers=HEADERS, stream=PartialStream()), "client_timeout", True),
            (httpx.Response(429), "http_429", False),
            (httpx.Response(200, headers=HEADERS, content=b"data: invalid\n\n"),
             "transport_or_protocol_error", False),
        )
        for response, outcome, delta_seen in replies:
            with self.subTest(outcome=outcome):
                once = iter([response])
                attempts = await self.sample(lambda _: next(once))
                self.assertEqual(len(attempts), 1)
                self.assertEqual(attempts[0]["outcome"], outcome)
                self.assertEqual(attempts[0]["delta_seen"], delta_seen)

    async def test_stops_after_two_attempt_deadlines(self):
        async def stalled(_):
            await asyncio.sleep(1)
            raise AssertionError("Attempt deadline was not enforced")

        with patch("rehearsal.rollout_probe.REQUEST_TIMEOUT", 0.02):
            attempts = await self.sample(stalled)
        self.assertEqual([row["outcome"] for row in attempts], ["client_timeout", "client_timeout"])
