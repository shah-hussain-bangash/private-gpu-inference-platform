"""Bound stalled ASGI response delivery without starting a worker or listening socket."""
import asyncio
import json
from time import monotonic
import unittest

from platform_local.gateway import AdmittedStream, create_app
from platform_local.workloads import WorkloadLimiter, WorkloadPolicy
from test_gateway import TOKEN, HEADERS, PAYLOAD, client_for


class DeliveryDeadlineTests(unittest.IsolatedAsyncioTestCase):
    async def stalled_request(self, *, enrolled):
        closed = asyncio.Event()
        blocked = asyncio.Event()
        limiter = WorkloadLimiter([WorkloadPolicy(
            name="fixture", subject="synthetic-client", max_inflight=1,
            requests_per_minute=30, max_output_tokens=128,
        )]) if enrolled else None

        async def authenticate(request):
            request.state.workload_subject = "synthetic-client"
            return request.headers.get("Authorization") == HEADERS["Authorization"]

        async def backend(request):
            try:
                yield "synthetic answer"
            finally:
                closed.set()

        app = create_app(TOKEN, backend, max_concurrent=1, timeout_seconds=0.02,
                         workloads=limiter, authenticate=authenticate)
        body = json.dumps({**PAYLOAD, "stream": True}).encode()
        received = False
        sent = []

        async def receive():
            nonlocal received
            if not received:
                received = True
                return {"type": "http.request", "body": body, "more_body": False}
            await asyncio.Future()

        async def send(message):
            if message["type"] == "http.response.body" and message.get("body"):
                blocked.set()
                await asyncio.Future()
            sent.append(message)

        scope = {"type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
                 "http_version": "1.1", "method": "POST", "scheme": "http",
                 "path": "/v1/chat/completions", "raw_path": b"/v1/chat/completions",
                 "query_string": b"", "root_path": "",
                 "headers": [(b"authorization", HEADERS["Authorization"].encode()),
                             (b"content-type", b"application/json")],
                 "client": ("127.0.0.1", 12345), "server": ("test", 80)}
        task = asyncio.create_task(app(scope, receive, send))
        try:
            await asyncio.wait_for(blocked.wait(), 2)
            async with client_for(app) as client:
                overload = await client.post("/v1/chat/completions", headers=HEADERS, json=PAYLOAD)
                self.assertEqual(overload.status_code, 429)
                start = monotonic()
                done, _ = await asyncio.wait({task}, timeout=6.5)
                self.assertTrue(done, "Stalled delivery retained the only admission slot past its budget.")
                result = (await asyncio.gather(task, return_exceptions=True))[0]
                self.assertIsInstance(result, TimeoutError)
                self.assertLess(monotonic() - start, 6.5)
                self.assertTrue(closed.is_set())
                metrics = (await client.get("/metrics", headers=HEADERS)).json()
                self.assertEqual(metrics["active"], 0)
                self.assertEqual(metrics["outcomes"].get("cancelled"), 1)
                self.assertNotIn("completed", metrics["outcomes"])
                if limiter:
                    self.assertEqual(limiter.get("synthetic-client").inflight, 0)
                following = await client.post("/v1/chat/completions", headers=HEADERS, json=PAYLOAD)
                self.assertEqual(following.status_code, 200)
                self.assertEqual(following.json()["result"], "synthetic answer")
            self.assertFalse(any(m["type"] == "http.response.body" for m in sent))
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def test_unenrolled_local_stream_delivery_is_bounded(self):
        await self.stalled_request(enrolled=False)

    async def test_memory_workload_stream_delivery_is_bounded(self):
        await self.stalled_request(enrolled=True)

    async def test_caller_cancellation_closes_body_and_releases_once(self):
        entered = asyncio.Event()
        cleanup = []

        async def body():
            try:
                yield b"partial"
            finally:
                cleanup.append("body")

        async def release():
            cleanup.append("release")

        async def send(message):
            if message["type"] == "http.response.body":
                entered.set()
                await asyncio.Future()

        async def receive():
            await asyncio.Future()

        response = AdmittedStream(body(), release, delivery_timeout=1)
        task = asyncio.create_task(response(
            {"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send))
        try:
            await asyncio.wait_for(entered.wait(), 1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(cleanup, ["body", "release"])
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def test_legacy_asgi_send_timeout_closes_body_and_releases_once(self):
        cleanup = []

        async def body():
            try:
                yield b"partial"
            finally:
                cleanup.append("body")

        async def release():
            cleanup.append("release")

        async def send(message):
            if message["type"] == "http.response.body":
                await asyncio.Future()

        async def receive():
            await asyncio.Future()

        response = AdmittedStream(body(), release, delivery_timeout=0.03)
        with self.assertRaises(TimeoutError):
            await response({"type": "http", "asgi": {"spec_version": "2.0"}}, receive, send)
        self.assertEqual(cleanup, ["body", "release"])

    async def test_inference_completion_does_not_prove_terminal_delivery(self):
        inference = []
        cleanup = []
        sent = []

        async def body():
            try:
                yield b"partial"
                inference.append("completed")
                yield b"terminal"
            finally:
                cleanup.append("body")

        async def release():
            cleanup.append("release")

        async def send(message):
            if message.get("body") == b"terminal":
                await asyncio.Future()
            sent.append(message)

        async def receive():
            await asyncio.Future()

        response = AdmittedStream(body(), release, delivery_timeout=0.03)
        with self.assertRaises(TimeoutError):
            await response({"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)
        self.assertEqual(inference, ["completed"])
        self.assertEqual(cleanup, ["body", "release"])
        self.assertEqual([m["body"] for m in sent if m["type"] == "http.response.body"], [b"partial"])


if __name__ == "__main__":
    unittest.main()
