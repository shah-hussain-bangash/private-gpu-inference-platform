"""Synthetic local-release approval controls; no real model or endpoint."""
import asyncio
from contextlib import aclosing
import unittest

import httpx

from platform_local.gateway import (
    GenerationRequest, Message, OUTPUT_LIMIT, PROBE_DELTA_LIMIT, Revision, create_app, probe_revision,
)
from platform_local.vllm_backend import VllmBackend
from test_gateway import HEADERS, PAYLOAD, TOKEN, client_for
from test_release import OPERATOR, OPERATOR_TOKEN, change
import test_vllm_backend as wire_fixture


async def prefix_only_probe(revision):
    # Parent a6f1754's probe body, renamed for a controlled legacy-function comparison.
    for prompt in ("Local release check", "اختبار الإصدار المحلي"):
        request = GenerationRequest(
            model="local-test", messages=[Message(role="user", content=prompt)], max_tokens=1,
        )
        async with aclosing(revision.backend(request)) as source:
            first = await anext(source, "")
            if not isinstance(first, str) or not first.strip():
                return False
    return True


class CompleteProbeTests(unittest.IsolatedAsyncioTestCase):
    async def assert_blocked(self, backend, *, timeout=1):
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=backend,
                         timeout_seconds=timeout, max_concurrent=1)
        async with client_for(app) as client:
            checked = await asyncio.wait_for(change(client, "validate", 0), 2)
            self.assertEqual(checked.status_code, 200)
            self.assertEqual(checked.json()["candidate_check"], "failed")
            self.assertEqual((await change(client, "promote", 1)).status_code, 409)
            active = await client.get("/internal/releases", headers=OPERATOR)
            self.assertEqual(active.json()["active_revision"], "local-stable")
            self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 0)
            response = await client.post("/v1/chat/completions", json=PAYLOAD, headers=HEADERS)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["X-Model-Revision"], "local-stable")

    async def test_legacy_prefix_accepts_late_failure_but_candidate_gate_blocks_it(self):
        for fail_language in ("en", "ar"):
            closed = []
            async def backend(request):
                language = "en" if request.messages[0].content.isascii() else "ar"
                try:
                    yield "synthetic prefix"
                    if language == fail_language:
                        raise RuntimeError("synthetic late failure")
                finally:
                    closed.append(language)
            with self.subTest(language=fail_language):
                self.assertTrue(await prefix_only_probe(Revision("candidate", backend)))
                self.assertEqual(closed, ["en", "ar"])
                closed.clear()
                await self.assert_blocked(backend)
                self.assertEqual(closed, ["en"] if fail_language == "en" else ["en", "ar"])

    async def test_vllm_prefix_requires_valid_end_of_stream_before_approval(self):
        good = wire_fixture.frame("prefix") + wire_fixture.frame(finished="stop") + b"data: [DONE]\n\n"
        cases = [
            ("truncated", wire_fixture.frame("prefix"), False),
            ("no_done", wire_fixture.frame("prefix") + wire_fixture.frame(finished="stop"), False),
            ("late_error", wire_fixture.frame("prefix") + b'data: {"error":"synthetic"}\n\n', False),
            ("valid", good, True),
        ]
        for label, payload, passes in cases:
            streams = []
            def upstream(_request):
                stream = wire_fixture.FragmentedStream(payload)
                streams.append(stream)
                return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=stream)
            backend = VllmBackend(
                "http://127.0.0.1:8001", "approved", transport=httpx.MockTransport(upstream),
            )
            with self.subTest(label=label):
                self.assertTrue(await prefix_only_probe(Revision("candidate", backend)))
                self.assertTrue(all(stream.closed for stream in streams))
                streams.clear()
                if passes:
                    self.assertTrue(await probe_revision(Revision("candidate", backend)))
                else:
                    await self.assert_blocked(backend)
                self.assertTrue(streams)
                self.assertTrue(all(stream.closed for stream in streams))

    async def test_invalid_late_chunks_and_utf8_output_limits_block_approval(self):
        for label, chunks in (
            ("late_type", ["prefix", 123]),
            ("first_byte_limit", ["x" * (OUTPUT_LIMIT + 1)]),
            ("late_utf8_byte_limit", ["ok", "ع" * (OUTPUT_LIMIT // 2)]),
            ("invalid_unicode", ["prefix", "\ud800"]),
        ):
            closed = []
            async def backend(_request):
                try:
                    for chunk in chunks:
                        yield chunk
                finally:
                    closed.append(True)
            with self.subTest(label=label):
                await self.assert_blocked(backend)
                self.assertEqual(closed, [True])
        async def boundary(_request):
            yield "ok"
            yield "ع" * ((OUTPUT_LIMIT - 2) // 2)
        self.assertTrue(await probe_revision(Revision("boundary", boundary)))

    async def test_delta_budget_counts_empty_chunks_and_accepts_exact_boundary(self):
        for extra, passes in ((0, True), (1, False)):
            yielded = []
            closed = []
            async def backend(_request):
                try:
                    for index in range(PROBE_DELTA_LIMIT + extra):
                        yielded.append(index)
                        yield "prefix" if index == 0 else ""
                finally:
                    closed.append(True)
            with self.subTest(extra=extra):
                self.assertEqual(await probe_revision(Revision("candidate", backend)), passes)
                self.assertEqual(len(yielded), PROBE_DELTA_LIMIT * 2 if passes else PROBE_DELTA_LIMIT + 1)
                self.assertEqual(len(closed), 2 if passes else 1)

    async def test_existing_timeout_covers_a_candidate_that_stalls_after_prefix(self):
        closed = asyncio.Event()
        async def backend(_request):
            try:
                yield "prefix"
                await asyncio.Event().wait()
            finally:
                closed.set()
        await self.assert_blocked(backend, timeout=.03)
        self.assertTrue(closed.is_set())

    async def test_cancellation_closes_source_and_restores_capacity_without_approval(self):
        entered, closed = asyncio.Event(), asyncio.Event()
        async def backend(_request):
            try:
                yield "prefix"
                entered.set()
                await asyncio.Event().wait()
            finally:
                closed.set()
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=backend, max_concurrent=1)
        async with client_for(app) as client:
            task = asyncio.create_task(change(client, "validate", 0))
            try:
                await asyncio.wait_for(entered.wait(), 2)
                overloaded = await client.post("/v1/chat/completions", json=PAYLOAD, headers=HEADERS)
                self.assertEqual(overloaded.status_code, 429)
            finally:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertTrue(closed.is_set())
            self.assertEqual((await client.get("/metrics", headers=HEADERS)).json()["active"], 0)
            state = (await client.get("/internal/releases", headers=OPERATOR)).json()
            self.assertEqual(state["candidate_check"], "pending")
            self.assertEqual(state["generation"], 0)
            self.assertEqual((await change(client, "promote", 0)).status_code, 409)

    async def test_completed_bilingual_probe_keeps_validate_promote_rollback_lifecycle(self):
        completed, budgets = [], []
        async def backend(request):
            language = "en" if request.messages[0].content.isascii() else "ar"
            budgets.append(request.max_tokens)
            yield "prefix"
            yield ""
            yield " tail"
            completed.append(language)
        app = create_app(TOKEN, release_token=OPERATOR_TOKEN, candidate_backend=backend)
        async with client_for(app) as client:
            result = await change(client, "validate", 0)
            self.assertEqual(result.json()["candidate_check"], "passed")
            self.assertEqual(completed, ["en", "ar"])
            self.assertEqual(budgets, [1, 1])
            self.assertEqual((await change(client, "promote", 1)).json()["active_revision"], "local-candidate")
            rolled = await change(client, "rollback", 2)
            self.assertEqual(rolled.json()["active_revision"], "local-stable")
            self.assertEqual(rolled.json()["candidate_check"], "pending")

    async def test_first_delta_nonblank_requirement_is_preserved(self):
        for first in ("", " ", 0, None):
            async def backend(_request):
                yield first
                yield "later text"
            with self.subTest(first=first):
                self.assertFalse(await prefix_only_probe(Revision("legacy", backend)))
                await self.assert_blocked(backend)
