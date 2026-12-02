import asyncio
import unittest

import httpx

from platform_local.health_watch import HealthTransitions, watch


class HealthWatchTests(unittest.IsolatedAsyncioTestCase):
    def test_debounces_flapping_and_emits_only_one_transition(self):
        transitions = HealthTransitions()
        states = [
            "healthy", "healthy", "upstream_unready", "healthy",
            "upstream_unready", "upstream_unready", "upstream_unready",
            "healthy", "upstream_unready", "healthy", "healthy", "healthy",
        ]
        events = [event for state in states if (event := transitions.observe(state))]
        self.assertEqual([(event["event"], event["state"]) for event in events], [
            ("unhealthy", "upstream_unready"), ("recovered", "healthy"),
        ])
        self.assertTrue(all(event["consecutive_polls"] == 2 for event in events))

    def test_detects_an_unhealthy_start_without_a_spurious_recovery(self):
        transitions = HealthTransitions(failures=1)
        event = transitions.observe("gateway_unavailable")
        self.assertIsNone(event["previous"])
        self.assertEqual(event["event"], "unhealthy")
        self.assertIsNone(transitions.observe("healthy"))

    async def test_distinguishes_gateway_failure_from_bad_readiness_probe(self):
        health = iter([502, 200])
        stop = asyncio.Event()
        events = []

        def request_handler(request):
            if request.url.path == "/healthz":
                return httpx.Response(next(health))
            return httpx.Response(404)

        def record(event):
            events.append(event)
            if len(events) == 2:
                stop.set()

        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(request_handler),
        ) as client, asyncio.timeout(1):
            await watch(client, stop=stop, emit=record, interval=0.001, failures=1)
        self.assertEqual([event["state"] for event in events], ["gateway_unavailable", "readiness_probe_failed"])
