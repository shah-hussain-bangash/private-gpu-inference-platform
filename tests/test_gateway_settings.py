"""Gateway startup settings must retain finite deadlines and integer admission."""

import asyncio
import unittest

from httpx import ASGITransport, AsyncClient

from platform_local.gateway import create_app


TOKEN = "synthetic-config-test"
HEADERS = {"Authorization": "Bearer " + TOKEN}
PAYLOAD = {"model": "local-test", "messages": [{"role": "user", "content": "Fixture"}]}


class GatewaySettingsTests(unittest.TestCase):
    def test_concurrency_requires_a_positive_integer(self):
        for value in (0, -1, True, False, 1.0, 1.5, float("inf"), float("-inf"),
                      float("nan"), "2", None):
            with self.subTest(value=repr(value)):
                with self.assertRaisesRegex(ValueError, "Concurrency"):
                    create_app(TOKEN, max_concurrent=value)

    def test_timeout_requires_a_finite_positive_number(self):
        for value in (0, -1, True, False, float("inf"), float("-inf"),
                      float("nan"), "5", None, 10 ** 400):
            with self.subTest(value=repr(value)):
                with self.assertRaisesRegex(ValueError, "Timeout"):
                    create_app(TOKEN, timeout_seconds=value)

    def test_positive_integer_and_fractional_timeout_settings_remain_supported(self):
        for concurrency, timeout in ((1, 1), (2, 0.01), (64, 5.0)):
            with self.subTest(concurrency=concurrency, timeout=timeout):
                app = create_app(TOKEN, max_concurrent=concurrency, timeout_seconds=timeout)
                self.assertTrue(any(route.path == "/v1/chat/completions" for route in app.routes))


class GatewayDeadlineSettingsTests(unittest.IsolatedAsyncioTestCase):
    async def test_fractional_deadline_closes_source_and_releases_the_slot(self):
        closed = asyncio.Event()
        recovered = False

        async def backend(_request):
            if recovered:
                yield "ok"
                return
            try:
                await asyncio.Event().wait()
                yield "unreachable"
            finally:
                closed.set()

        app = create_app(TOKEN, backend, max_concurrent=1, timeout_seconds=0.02)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://fixture",
                               headers=HEADERS) as client:
            async with asyncio.timeout(5):
                failed = await client.post("/v1/chat/completions", json=PAYLOAD)
                self.assertEqual(failed.status_code, 504)
                self.assertEqual(failed.json()["error"]["category"], "generation_timeout")
                self.assertTrue(closed.is_set())
                self.assertEqual((await client.get("/metrics")).json()["active"], 0)
                recovered = True
                following = await client.post("/v1/chat/completions", json=PAYLOAD)
                self.assertEqual(following.status_code, 200)
                self.assertEqual(following.json()["result"], "ok")


if __name__ == "__main__":
    unittest.main()
