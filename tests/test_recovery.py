import unittest

import httpx

from platform_local.recovery import observe_recovery


def inference(status="completed"):
    events = 'data: {"type":"delta","delta":"approved"}\n\n'
    events += 'data: {"type":"' + status + '"}\n\n'
    return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=events)


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def run_drill(self, handler, messages):
        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handler),
        ) as client:
            return await observe_recovery(
                client, label="test", timeout=0.1, interval=0.001, announce=messages.append,
            )

    async def test_recovery_requires_observed_readiness_failure_and_successful_inference(self):
        readiness_codes = iter((200, 503, 200, 200))
        inference_outcomes = iter(("completed", "backend_failure", "completed"))

        def handler(request):
            if request.url.path == "/readyz":
                return httpx.Response(next(readiness_codes))
            if request.url.path == "/healthz":
                return httpx.Response(200)
            return inference(next(inference_outcomes))

        messages = []
        result = await self.run_drill(handler, messages)
        self.assertEqual(result["status"], "recovered")
        self.assertEqual(result["recovery_probe_outcome"], "completed")
        self.assertTrue(result["recovery_probe_exact_match"])
        self.assertEqual(len(messages), 2)
        checkpoints = result["checkpoint_elapsed_seconds"]
        self.assertLessEqual(checkpoints["upstream_unready"], checkpoints["upstream_ready_after_outage"])
        self.assertLessEqual(checkpoints["upstream_ready_after_outage"], checkpoints["post_outage_inference_completed"])
        self.assertGreaterEqual(result["observed_unready_to_success_seconds"], 0)

    async def test_gateway_downtime_is_not_counted_as_an_upstream_outage(self):
        def handler(request):
            if request.url.path == "/healthz" and messages:
                return httpx.Response(502)
            if request.method == "GET":
                return httpx.Response(200)
            return inference()

        messages = []
        result = await self.run_drill(handler, messages)
        self.assertEqual(result["status"], "outage_not_observed")
        self.assertGreater(result["gateway_unavailable_polls"], 0)
        self.assertIsNone(result["observed_unready_to_success_seconds"])

    async def test_failed_baseline_does_not_prompt_for_outage(self):
        def handler(request):
            if request.method == "GET":
                return httpx.Response(200)
            return httpx.Response(401)

        messages = []
        result = await self.run_drill(handler, messages)
        self.assertEqual(result["status"], "baseline_failed")
        self.assertEqual(result["baseline_probe_outcome"], "http_401")
        self.assertEqual(messages, [])

    async def test_readiness_without_inference_still_times_out(self):
        codes = iter((200, 503))

        def handler(request):
            if request.url.path == "/readyz":
                return httpx.Response(next(codes, 200))
            if request.url.path == "/healthz":
                return httpx.Response(200)
            return inference("backend_failure" if len(messages) == 2 else "completed")

        messages = []
        result = await self.run_drill(handler, messages)
        self.assertEqual(result["status"], "recovery_not_observed")
        self.assertEqual(result["recovery_probe_outcome"], "backend_failure")
        self.assertIsNone(result["observed_unready_to_success_seconds"])
