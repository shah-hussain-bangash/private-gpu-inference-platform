import json
import unittest

import httpx

from platform_local.benchmark import run
from platform_local.gateway import create_app
from platform_local.vllm_backend import VllmBackend, validated_origin
from rehearsal.cpu_gateway import ANSWER_FORMAT, ANSWER_GRAMMAR
from test_gateway import HEADERS, PAYLOAD, TOKEN, client_for


def frame(content=None, finished=None):
    delta = {} if content is None else {"content": content}
    message = {"choices": [{"index": 0, "delta": delta, "finish_reason": finished}]}
    return ("data: " + json.dumps(message, ensure_ascii=False) + "\r\n\r\n").encode()


class FragmentedStream(httpx.AsyncByteStream):
    def __init__(self, payload):
        self.payload = payload
        self.closed = False

    async def __aiter__(self):
        for offset in range(0, len(self.payload), 7):
            yield self.payload[offset : offset + 7]

    async def aclose(self):
        self.closed = True


class VllmTests(unittest.IsolatedAsyncioTestCase):
    async def test_operator_configured_backend_preserves_fragments_and_bounds(self):
        stream = FragmentedStream(
            frame("نعم") + frame(" بالتأكيد") + frame(finished="stop") + b"data: [DONE]\n\n"
        )

        def upstream(request):
            self.assertEqual(request.url.path, "/v1/chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer upstream-fixture")
            self.assertEqual(json.loads(request.content)["model"], "approved")
            self.assertNotIn("grammar", json.loads(request.content))
            self.assertEqual(json.loads(request.content)["max_tokens"], 1)
            self.assertEqual(json.loads(request.content)["messages"], PAYLOAD["messages"])
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=stream)

        backend = VllmBackend(
            "http://127.0.0.1:8001", "approved", "upstream-fixture", transport=httpx.MockTransport(upstream),
        )
        async with client_for(create_app(TOKEN, backend)) as client:
            result = await client.post(
                "/v1/chat/completions", json={**PAYLOAD, "max_tokens": 1}, headers=HEADERS
            )
            self.assertEqual(result.json()["result"], "نعم بالتأكيد")
            self.assertTrue(stream.closed)

    async def test_operator_grammar_is_forwarded_without_rewriting_output(self):
        def upstream(request):
            self.assertEqual(json.loads(request.content)["grammar"], ANSWER_GRAMMAR)
            return httpx.Response(
                200, headers={"Content-Type": "text/event-stream"},
                content=frame("P-08") + frame(finished="stop") + b"data: [DONE]\n\n",
            )

        backend = VllmBackend(
            "http://127.0.0.1:8001", "approved", grammar=ANSWER_GRAMMAR,
            transport=httpx.MockTransport(upstream),
        )
        async with client_for(create_app(TOKEN, backend)) as client:
            response = await client.post("/v1/chat/completions", json=PAYLOAD, headers=HEADERS)
        self.assertEqual(response.json()["result"], "P-08")
        for answer in ("999999", "P-08", "S123", "UNKNOWN"):
            self.assertIsNotNone(ANSWER_FORMAT.fullmatch(answer))
        for answer in ("850 AED", "٨٥٠", "P-", "0000000", "UNKNOWN."):
            self.assertIsNone(ANSWER_FORMAT.fullmatch(answer))

    async def test_truncated_upstream_is_a_failed_request(self):
        upstream = httpx.MockTransport(
            lambda _: httpx.Response(200, headers={"Content-Type": "text/event-stream"}, content=frame("partial"))
        )
        backend = VllmBackend("https://inference.example", "approved", transport=upstream)
        async with client_for(create_app(TOKEN, backend)) as client:
            result = await client.post(
                "/v1/chat/completions", json={**PAYLOAD, "stream": True}, headers=HEADERS
            )
            self.assertIn('"type": "backend_failure"', result.text)
            self.assertNotIn('"type": "completed"', result.text)

    async def test_readiness_reflects_upstream_failure(self):
        def upstream(request):
            self.assertEqual(request.url.path, "/health")
            return httpx.Response(503)

        backend = VllmBackend("https://inference.example", "approved", transport=httpx.MockTransport(upstream))
        async with client_for(create_app(TOKEN, backend, readiness_check=backend.ready)) as client:
            self.assertEqual((await client.get("/healthz")).status_code, 200)
            self.assertEqual((await client.get("/readyz")).status_code, 503)

    def test_origin_is_operator_controllable_and_rejects_plain_remote_http(self):
        for origin in ("http://inference.example", "https://user@inference.example", "https://example.test/v1"):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                validated_origin(origin)

    async def test_benchmark_keeps_failure_outcomes_and_language_denominators(self):
        async def backend(request):
            if request.messages[0].content.isascii():
                yield "approved"
                return
            raise ValueError("synthetic backend error")

        transport = httpx.ASGITransport(app=create_app(TOKEN, backend))
        async with httpx.AsyncClient(transport=transport, base_url="http://test", headers=HEADERS) as client:
            result = await run(client, 4, 2, 1, run_label="local-fixture")
        self.assertEqual(result["warmup_outcomes"], {"completed": 1})
        self.assertEqual(result["outcomes"], {"completed": 2, "backend_failure": 2})
        self.assertEqual(result["exact_match"], {
            "ar": {"attempted": 2, "matched": 0}, "en": {"attempted": 2, "matched": 2},
        })
        self.assertIsNotNone(result["p95_time_to_first_delta_ms"])
