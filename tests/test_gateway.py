import asyncio
import unittest
from contextlib import asynccontextmanager

from httpx import ASGITransport, AsyncClient

from platform_local.gateway import BODY_LIMIT, create_app


TOKEN = "local-test-key"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
PAYLOAD = {"model": "local-test", "messages": [{"role": "user", "content": "مرحبا"}]}


@asynccontextmanager
async def client_for(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


class GatewayTests(unittest.IsolatedAsyncioTestCase):
    async def test_authentication_and_validation_precede_backend(self):
        calls = []

        async def backend(request):
            calls.append(request)
            yield "ok"

        async with client_for(create_app(TOKEN, backend)) as client:
            self.assertEqual((await client.post("/v1/chat/completions", json=PAYLOAD)).status_code, 401)
            invalid = await client.post(
                "/v1/chat/completions", json={**PAYLOAD, "max_tokens": 129}, headers=HEADERS
            )
            self.assertEqual(invalid.status_code, 400)
            self.assertEqual(calls, [])
            result = await client.post("/v1/chat/completions", json=PAYLOAD, headers=HEADERS)
            self.assertEqual(result.json()["result"], "ok")
            self.assertEqual(result.json()["request_id"], result.headers["X-Request-ID"])
            self.assertEqual(len(calls), 1)

    async def test_body_limit_and_telemetry_payload_exclusion(self):
        app = create_app(TOKEN)
        marker = "private-payload-for-local-test"
        sample = {"model": "local-test", "messages": [{"role": "user", "content": marker}]}
        async with client_for(app) as client:
            with self.assertLogs("platform_local.gateway", level="INFO") as logs:
                response = await client.post("/v1/chat/completions", json=sample, headers=HEADERS)
                over = await client.post(
                    "/v1/chat/completions", content=b"x" * (BODY_LIMIT + 1), headers=HEADERS
                )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(over.status_code, 413)
            self.assertEqual((await client.get("/metrics")).status_code, 401)
            metrics = await client.get("/metrics", headers=HEADERS)
            self.assertNotIn(marker, metrics.text + " ".join(logs.output))
            self.assertEqual(metrics.json()["active"], 0)

    async def test_overload_fails_fast_and_cancellation_releases_capacity(self):
        started = asyncio.Event()
        closed = asyncio.Event()

        async def backend(request):
            try:
                started.set()
                await asyncio.Future()
                yield "unused"
            finally:
                closed.set()

        async with client_for(create_app(TOKEN, backend, max_concurrent=1)) as client:
            pending = asyncio.create_task(
                client.post("/v1/chat/completions", json={**PAYLOAD, "stream": True}, headers=HEADERS)
            )
            try:
                await asyncio.wait_for(started.wait(), 2)
                overload = await client.post("/v1/chat/completions", json=PAYLOAD, headers=HEADERS)
                self.assertEqual(overload.status_code, 429)
                self.assertEqual(overload.headers["Retry-After"], "1")
            finally:
                pending.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await pending
            self.assertTrue(closed.is_set())
            metrics = (await client.get("/metrics", headers=HEADERS)).json()
            self.assertEqual(metrics["active"], 0)
            self.assertEqual(metrics["outcomes"]["cancelled"], 1)

    async def test_timeout_has_distinct_stream_and_json_outcomes(self):
        async def backend(request):
            yield "partial"
            await asyncio.Future()

        async with client_for(create_app(TOKEN, backend, timeout_seconds=0.1)) as client:
            stream = await client.post(
                "/v1/chat/completions", json={**PAYLOAD, "stream": True}, headers=HEADERS
            )
            self.assertEqual(stream.status_code, 200)
            self.assertIn('"type": "delta"', stream.text)
            self.assertIn('"type": "generation_timeout"', stream.text)
            result = await client.post("/v1/chat/completions", json=PAYLOAD, headers=HEADERS)
            self.assertEqual(result.status_code, 504)
            self.assertEqual(result.json()["error"]["category"], "generation_timeout")

    async def test_stream_stops_at_output_bound_and_completes(self):
        async with client_for(create_app(TOKEN)) as client:
            stream = await client.post(
                "/v1/chat/completions",
                json={**PAYLOAD, "stream": True, "max_tokens": 1},
                headers=HEADERS,
            )
            self.assertEqual(stream.text.count('"type": "delta"'), 1)
            self.assertIn('"type": "completed"', stream.text)
            self.assertEqual((await client.get("/readyz")).json()["status"], "local-test-backend")
