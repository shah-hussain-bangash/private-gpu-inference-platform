"""Synthetic upstream protocol regressions; no real model or network."""
import json
import unittest

import httpx

from platform_local.gateway import GenerationRequest, create_app
from platform_local.vllm_backend import VllmBackend
from test_gateway import HEADERS, PAYLOAD, TOKEN, client_for
from test_vllm_backend import FragmentedStream, frame


DONE = b"data: [DONE]\n\n"


def event(choices):
    return ("data: " + json.dumps({"choices": choices}) + "\n\n").encode()


class UpstreamFinishTests(unittest.IsolatedAsyncioTestCase):
    def backend(self, payload):
        stream = FragmentedStream(payload)
        transport = httpx.MockTransport(
            lambda _: httpx.Response(
                200, headers={"Content-Type": "text/event-stream"}, stream=stream,
            )
        )
        return VllmBackend("http://127.0.0.1:8001", "approved", transport=transport), stream

    async def test_choice_after_finish_is_failure_in_both_response_modes(self):
        for streaming in (False, True):
            for tail in (frame("extra"), frame(finished="stop"), frame()):
                with self.subTest(streaming=streaming, tail=tail):
                    backend, upstream = self.backend(frame("partial", "stop") + tail + DONE)
                    app = create_app(TOKEN, backend)
                    async with client_for(app) as client:
                        response = await client.post(
                            "/v1/chat/completions",
                            json={**PAYLOAD, "stream": streaming}, headers=HEADERS,
                        )
                        if streaming:
                            self.assertEqual(response.status_code, 200)
                            self.assertIn('"type": "backend_failure"', response.text)
                            self.assertNotIn('"type": "completed"', response.text)
                            self.assertNotIn('"delta": "extra"', response.text)
                        else:
                            self.assertEqual(response.status_code, 502)
                            self.assertEqual(response.json()["error"]["category"], "backend_failure")
                            self.assertNotIn("result", response.json())
                        metrics = (await client.get("/metrics", headers=HEADERS)).json()
                        self.assertEqual(metrics["active"], 0)
                        self.assertEqual(metrics["outcomes"].get("backend_failure"), 1)
                        self.assertNotIn("completed", metrics["outcomes"])
                    self.assertTrue(upstream.closed)

    async def test_multiple_choices_do_not_expose_partial_frame_text(self):
        choices = [
            {"index": 0, "delta": {"content": "must-not-leak"}, "finish_reason": None},
            {"index": 0, "delta": {}, "finish_reason": "stop"},
        ]
        backend, upstream = self.backend(event(choices) + DONE)
        seen = []
        with self.assertRaises(ValueError):
            async for delta in backend(GenerationRequest.model_validate(PAYLOAD)):
                seen.append(delta)
        self.assertEqual(seen, [])
        self.assertTrue(upstream.closed)

    async def test_choice_index_must_be_integer_zero(self):
        for index in (False, 0.0, "0", None, 1):
            with self.subTest(index=index):
                payload = event([{
                    "index": index, "delta": {"content": "must-not-leak"}, "finish_reason": "stop",
                }]) + DONE
                backend, upstream = self.backend(payload)
                seen = []
                with self.assertRaises(ValueError):
                    async for delta in backend(GenerationRequest.model_validate(PAYLOAD)):
                        seen.append(delta)
                self.assertEqual(seen, [])
                self.assertTrue(upstream.closed)

    async def test_unsupported_finish_reason_is_rejected_before_frame_text(self):
        for reason in ("content_filter", "tool_calls", "", False, [], {}):
            with self.subTest(reason=reason):
                payload = event([{
                    "index": 0, "delta": {"content": "must-not-leak"}, "finish_reason": reason,
                }]) + frame(finished="stop") + DONE
                backend, upstream = self.backend(payload)
                seen = []
                with self.assertRaises(ValueError):
                    async for delta in backend(GenerationRequest.model_validate(PAYLOAD)):
                        seen.append(delta)
                self.assertEqual(seen, [])
                self.assertTrue(upstream.closed)

    async def test_supported_finish_with_final_text_and_empty_choice_metadata(self):
        for reason in ("stop", "length"):
            with self.subTest(reason=reason):
                payload = frame("نعم") + frame(" بالتأكيد", reason) + event([]) + DONE
                backend, upstream = self.backend(payload)
                seen = [
                    delta async for delta in backend(GenerationRequest.model_validate(PAYLOAD))
                ]
                self.assertEqual("".join(seen), "نعم بالتأكيد")
                self.assertTrue(upstream.closed)

    async def test_finish_and_done_are_both_required(self):
        for payload in (frame("partial") + DONE, frame("partial", "stop")):
            with self.subTest(payload=payload):
                backend, upstream = self.backend(payload)
                with self.assertRaises(ValueError):
                    _ = [
                        delta async for delta in backend(GenerationRequest.model_validate(PAYLOAD))
                    ]
                self.assertTrue(upstream.closed)
