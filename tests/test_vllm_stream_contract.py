"""Synthetic malformed upstream streams must not become successful completions."""
import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import unittest

import httpx

from platform_local.gateway import GenerationRequest, create_app
from platform_local.vllm_backend import VllmBackend
from test_vllm_backend import frame, FragmentedStream
from test_gateway import TOKEN, HEADERS, client_for


def with_metadata(payload, **fields):
    value = json.loads(payload.decode().split("data: ", 1)[1])
    return ("data: " + json.dumps({**value, **fields}) + "\n\n").encode()


class StreamContractTests(unittest.IsolatedAsyncioTestCase):
    def request(self):
        return GenerationRequest.model_validate({"model":"local-test", "max_tokens":16,
            "messages":[{"role":"user","content":"synthetic protocol check"}]})

    def backend(self, payload):
        return VllmBackend("http://127.0.0.1:8801", "approved", transport=httpx.MockTransport(
            lambda _: httpx.Response(200, headers={"Content-Type":"text/event-stream"}, content=payload)))

    async def test_text_after_supported_finish_is_rejected(self):
        payload = frame("first") + frame(finished="stop") + frame("must not append") + b"data: [DONE]\n\n"
        with self.assertRaises(ValueError):
            _ = [part async for part in self.backend(payload)(self.request())]

    async def test_reported_model_mismatch_is_rejected(self):
        payload = with_metadata(frame("wrong worker text"), model="different") + frame(finished="stop") + b"data: [DONE]\n\n"
        with self.assertRaises(ValueError):
            _ = [part async for part in self.backend(payload)(self.request())]

    async def test_completion_id_change_is_rejected(self):
        payload = with_metadata(frame("first"), id="one") + with_metadata(frame("second"), id="two")
        payload += frame(finished="stop") + b"data: [DONE]\n\n"
        with self.assertRaises(ValueError):
            _ = [part async for part in self.backend(payload)(self.request())]

    async def test_two_conflicting_aggregate_usage_reports_are_rejected(self):
        first = {"prompt_tokens":10,"completion_tokens":1,"total_tokens":11}
        second = {"prompt_tokens":10,"completion_tokens":2,"total_tokens":12}
        payload = frame("first") + frame(finished="stop")
        for usage in (first, second):
            payload += ("data: " + json.dumps({"choices":[],"usage":usage}) + "\n\n").encode()
        payload += b"data: [DONE]\n\n"
        with self.assertRaises(ValueError):
            _ = [part async for part in self.backend(payload)(self.request())]


    async def test_fragmented_arabic_with_consistent_metadata_and_usage_is_preserved(self):
        usage = {"prompt_tokens":10,"completion_tokens":2,"total_tokens":12}
        payload = with_metadata(frame("نعم"), id="one", model="approved")
        payload += with_metadata(frame(" بالتأكيد"), id="one", model="approved")
        payload += with_metadata(frame(finished="stop"), id="one", model="approved")
        payload += ("data: " + json.dumps({"choices":[],"usage":usage,"id":"one","model":"approved"}) + "\n\n").encode()
        payload += b"data: [DONE]\n\n"
        stream = FragmentedStream(payload)
        backend = VllmBackend("http://127.0.0.1:8801", "approved", transport=httpx.MockTransport(
            lambda _: httpx.Response(200, headers={"Content-Type":"text/event-stream"}, stream=stream)))
        request = self.request()
        self.assertEqual([part async for part in backend(request)], ["نعم", " بالتأكيد"])
        self.assertEqual(request._usage, usage)
        self.assertEqual(request._finish_reason, "stop")
        self.assertTrue(stream.closed)

    async def test_length_finish_is_preserved_without_guessing_usage(self):
        request = self.request()
        result = [part async for part in self.backend(frame("short", finished="length") + b"data: [DONE]\n\n")(request)]
        self.assertEqual(result, ["short"])
        self.assertEqual(request._finish_reason, "length")
        self.assertIsNone(request._usage)

    async def test_missing_optional_envelope_fields_remain_compatible(self):
        request = self.request()
        result = [part async for part in self.backend(frame("fixture") + frame(finished="stop") + b"data: [DONE]\n\n")(request)]
        self.assertEqual(result, ["fixture"])
        self.assertIsNone(request._usage)

    async def test_usage_is_committed_only_after_valid_done(self):
        usage = {"prompt_tokens":10,"completion_tokens":1,"total_tokens":11}
        payload = frame("first") + frame(finished="stop")
        payload += ("data: " + json.dumps({"choices":[],"usage":usage}) + "\n\n").encode()
        payload += b"data: [DONE]\n\n"
        request = self.request(); generator = self.backend(payload)(request)
        self.assertEqual(await anext(generator), "first")
        self.assertIsNone(request._usage)
        with self.assertRaises(StopAsyncIteration): await anext(generator)
        self.assertEqual(request._usage, usage)

    async def test_truncated_stream_never_commits_staged_usage(self):
        usage = {"prompt_tokens":10,"completion_tokens":1,"total_tokens":11}
        payload = frame("first") + frame(finished="stop")
        payload += ("data: " + json.dumps({"choices":[],"usage":usage}) + "\n\n").encode()
        request = self.request(); stream = FragmentedStream(payload)
        backend = VllmBackend("http://127.0.0.1:8801", "approved", transport=httpx.MockTransport(
            lambda _: httpx.Response(200, headers={"Content-Type":"text/event-stream"}, stream=stream)))
        with self.assertRaises(ValueError): _ = [part async for part in backend(request)]
        self.assertIsNone(request._usage)
        self.assertTrue(stream.closed)

    async def test_invalid_or_repeated_aggregate_usage_is_rejected(self):
        good = {"prompt_tokens":10,"completion_tokens":1,"total_tokens":11}
        for usage in ({}, [], {**good,"prompt_tokens":True}, {**good,"total_tokens":12},
                      {**good,"completion_tokens":-1}):
            with self.subTest(usage=usage):
                payload = frame(finished="stop") + ("data: " + json.dumps({"choices":[],"usage":usage}) + "\n\n").encode() + b"data: [DONE]\n\n"
                request = self.request()
                with self.assertRaises(ValueError): _ = [part async for part in self.backend(payload)(request)]
                self.assertIsNone(request._usage)
        repeated = ("data: " + json.dumps({"choices":[],"usage":good}) + "\n\n").encode()
        with self.assertRaises(ValueError):
            _ = [part async for part in self.backend(frame(finished="stop") + repeated * 2 + b"data: [DONE]\n\n")(self.request())]

    async def test_invalid_choice_frame_never_exposes_its_text(self):
        choice = {"index":0,"delta":{"content":"must not escape"},"finish_reason":None}
        cases = [{"choices":[{**choice,"index":False}]}, {"choices":[choice,choice]},
                 {"choices":[{**choice,"delta":None}]}, {"choices":[{**choice,"finish_reason":"tool_calls"}]},
                 {"choices":[{**choice,"delta":{"content":False}}]}, {"choices":{}}, [], {}]
        for value in cases:
            with self.subTest(value=value):
                payload = ("data: " + json.dumps(value) + "\n\n").encode() + frame(finished="stop") + b"data: [DONE]\n\n"
                parts = []
                with self.assertRaises(ValueError):
                    async for part in self.backend(payload)(self.request()): parts.append(part)
                self.assertEqual(parts, [])

    async def test_duplicate_nonfinite_and_invalid_unicode_events_are_rejected(self):
        for event in ('{"choices":[],"choices":[]}', '{"choices":[],"extra":NaN}',
                      '{"choices":[],"extra":1e999}', '{"choices":[{"index":0,"delta":{"content":"\\ud800"}}]}'):
            with self.subTest(event=event):
                payload = ("data: " + event + "\n\n").encode() + frame(finished="stop") + b"data: [DONE]\n\n"
                with self.assertRaises(ValueError): _ = [part async for part in self.backend(payload)(self.request())]

    async def test_invalid_reported_identity_is_rejected_before_content(self):
        for fields in ({"id":""},{"id":False},{"id":"x"*201},{"model":None},{"model":[]}, {"model":"different"}):
            with self.subTest(fields=fields):
                payload = with_metadata(frame("must not escape"), **fields) + frame(finished="stop") + b"data: [DONE]\n\n"
                parts = []
                with self.assertRaises(ValueError):
                    async for part in self.backend(payload)(self.request()): parts.append(part)
                self.assertEqual(parts, [])

    async def test_duplicate_finish_and_missing_finish_are_rejected(self):
        for payload in (frame(finished="stop") + frame(finished="length") + b"data: [DONE]\n\n",
                        frame("first") + b"data: [DONE]\n\n", b"data: [DONE]\n\n"):
            with self.assertRaises(ValueError): _ = [part async for part in self.backend(payload)(self.request())]

    async def test_buffered_gateway_failure_exposes_no_answer_and_records_failure(self):
        observations = []
        async def observe(value): observations.append(value)
        payload = frame("first") + frame(finished="stop") + frame("must not append") + b"data: [DONE]\n\n"
        async with client_for(create_app(TOKEN, self.backend(payload), observe=observe)) as client:
            response = await client.post("/v1/chat/completions", headers=HEADERS, json=self.request().model_dump())
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"]["category"], "backend_failure")
        self.assertNotIn("first", response.text)
        self.assertNotIn("must not append", response.text)
        self.assertEqual(observations[0].outcome, "backend_failure")
        self.assertIsNone(observations[0].usage)

    async def test_streaming_gateway_marks_partial_response_failed_in_both_protocols(self):
        payload = frame("first") + frame(finished="stop") + frame("must not append") + b"data: [DONE]\n\n"
        for standard in (False, True):
            headers = {**HEADERS, **({"X-Inference-Protocol":"openai"} if standard else {})}
            async with client_for(create_app(TOKEN, self.backend(payload))) as client:
                response = await client.post("/v1/chat/completions", headers=headers, json={**self.request().model_dump(),"stream":True})
            self.assertEqual(response.status_code, 200)
            self.assertIn("first", response.text)
            self.assertNotIn("must not append", response.text)
            self.assertIn("backend_failure", response.text)
            self.assertNotIn('"type": "completed"', response.text)
            self.assertNotIn('"finish_reason": "stop"', response.text)
            self.assertNotIn("[DONE]", response.text)

    async def test_failed_stream_releases_capacity_for_following_request(self):
        state = {"payload":frame("first") + frame(finished="stop") + frame("bad") + b"data: [DONE]\n\n"}
        backend = VllmBackend("http://127.0.0.1:8801", "approved", transport=httpx.MockTransport(
            lambda _: httpx.Response(200, headers={"Content-Type":"text/event-stream"}, content=state["payload"])))
        async with client_for(create_app(TOKEN, backend, max_concurrent=1)) as client:
            failed = await client.post("/v1/chat/completions", headers=HEADERS, json=self.request().model_dump())
            self.assertEqual(failed.status_code, 502)
            state["payload"] = frame("نعم", finished="stop") + b"data: [DONE]\n\n"
            passed = await client.post("/v1/chat/completions", headers=HEADERS, json=self.request().model_dump())
        self.assertEqual(passed.status_code, 200)
        self.assertEqual(passed.json()["result"], "نعم")

    async def test_real_owned_loopback_http_accepts_valid_and_refuses_post_finish_text(self):
        state = {"bad":False}
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args): pass
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length","0")))
                body = frame("نعم", finished="stop")
                if state["bad"]: body += frame("must not append")
                body += b"data: [DONE]\n\n"
                self.send_response(200); self.send_header("Content-Type","text/event-stream")
                self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        server = ThreadingHTTPServer(("127.0.0.1",0), Handler)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval":0.01}); thread.start()
        try:
            backend = VllmBackend(f"http://127.0.0.1:{server.server_port}", "approved")
            self.assertEqual([part async for part in backend(self.request())], ["نعم"])
            state["bad"] = True
            with self.assertRaises(ValueError): _ = [part async for part in backend(self.request())]
        finally:
            await asyncio.to_thread(server.shutdown); server.server_close()
            await asyncio.to_thread(thread.join, 2)
            self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()
