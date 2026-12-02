import unittest

import httpx

from platform_local.session import capture, declared_cost, gpu_row


OPTIONS = {
    "label": "fixture", "revision": "a" * 40, "model_revision": "fixture-model",
    "runtime_revision": "fixture-server", "requests": 4, "concurrency": 2, "warmup": 1,
}


def fixture(request):
    if request.url.path == "/readyz":
        return httpx.Response(200, json={"status": "upstream-healthy"})
    return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=(
        'data: {"type":"delta","delta":"approved"}\n\n'
        'data: {"type":"completed"}\n\n'
    ))


class SessionTests(unittest.IsolatedAsyncioTestCase):
    def test_telemetry_requires_one_device_with_numeric_values(self):
        device = gpu_row("GPU model, 550.1, 16000, 2000, 30")
        self.assertEqual(device["memory_used_mib"], 2000)
        self.assertEqual(device["utilization_pct"], 30)
        for invalid in ("GPU model, 550, 10, 20, 30", "GPU model, 550, 10, N/A, 30", ""):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                gpu_row(invalid)

    def test_rejects_incomplete_and_nonfinite_cost(self):
        self.assertIsNone(declared_cost(None, None, None))
        self.assertEqual(declared_cost("4.10", "AED", "actual")["amount"], "4.10")
        for amount, currency, basis in (("1", None, "estimate"), ("NaN", "AED", "actual")):
            with self.assertRaises(ValueError):
                declared_cost(amount, currency, basis)

    async def test_fixture_captures_both_profiles_without_gpu_or_cost_claims(self):
        async with httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(fixture)) as client:
            report = await capture(client, **OPTIONS, gpu_query=None)
            with self.assertRaises(ValueError):
                await capture(client, **OPTIONS, gpu_query=None, cost={"basis": "actual"})
        self.assertEqual(report["provenance"], "protocol-fixture-no-gpu")
        self.assertEqual(report["git_revision"], "a" * 40)
        self.assertIsNone(report["gpu_telemetry"])
        self.assertIsNone(report["declared_session_cost"])
        self.assertEqual([p["concurrency"] for p in report["profiles"]], [1, 2])
        self.assertTrue(all(p["outcomes"] == {"completed": 4} for p in report["profiles"]))

    async def test_pre_and_post_telemetry_are_separate_from_in_window_sampling(self):
        async def query():
            return gpu_row("Synthetic GPU fixture, 1.0, 16000, 2000, 30")

        async with httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(fixture)) as client:
            report = await capture(client, **OPTIONS, gpu_query=query)
        telemetry = report["gpu_telemetry"]
        self.assertEqual(telemetry["pre_profile_snapshot"]["memory_used_mib"], 2000)
        self.assertEqual(telemetry["post_profile_snapshot"]["memory_used_mib"], 2000)
        if telemetry["sample_count"] == 0:
            self.assertIsNone(telemetry["observed_peak_utilization_pct"])
