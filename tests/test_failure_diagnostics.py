"""Synthetic transport failures only; no real endpoint or inference model."""
import asyncio
from copy import deepcopy
import io
import json
import math
import os
import unittest
from contextlib import redirect_stdout
from unittest.mock import AsyncMock, patch

import httpx

from platform_local.benchmark import sample
from rehearsal import evaluate as evaluation
from rehearsal.release_gate import assess


FIXTURE = ("en", "synthetic prompt", "approved")


class FailureDiagnosticTests(unittest.IsolatedAsyncioTestCase):
    async def request(self, handler, **options):
        async with httpx.AsyncClient(base_url="https://fixture.invalid",
                                     transport=httpx.MockTransport(handler)) as client:
            return await sample(client, FIXTURE, **options)

    async def test_timeout_classes_are_allowlisted_and_error_contents_are_excluded(self):
        class PRIVATE_TIMEOUT_NAME(httpx.TimeoutException):
            pass
        for error_type, expected in (
            (httpx.ConnectTimeout, "ConnectTimeout"), (httpx.ReadTimeout, "ReadTimeout"),
            (httpx.WriteTimeout, "WriteTimeout"), (httpx.PoolTimeout, "PoolTimeout"),
            (PRIVATE_TIMEOUT_NAME, "TimeoutException"),
        ):
            records = []
            def handler(request):
                raise error_type("PRIVATE https://secret.invalid/?token=PRIVATE", request=request)
            with self.subTest(error=expected):
                result = await self.request(handler, observe_failure=records.append)
                self.assertEqual(result, ("en", "client_timeout", None, None, False))
                self.assertEqual(len(records), 1)
                self.assertEqual(set(records[0]), {"exception_type", "caller_elapsed_ms", "delta_event_seen"})
                self.assertEqual(records[0]["exception_type"], expected)
                self.assertFalse(records[0]["delta_event_seen"])
                self.assertTrue(math.isfinite(records[0]["caller_elapsed_ms"]))
                self.assertGreaterEqual(records[0]["caller_elapsed_ms"], 0)
                self.assertNotIn("PRIVATE", json.dumps(records))
        records = []
        def timeout(request):
            raise httpx.ConnectTimeout("PRIVATE", request=request)
        with patch("platform_local.benchmark.perf_counter", side_effect=[10, 10.25]):
            await self.request(timeout, observe_failure=records.append)
        self.assertEqual(records[0]["caller_elapsed_ms"], 250)

    async def test_read_timeout_after_delta_records_presence_without_partial_text(self):
        class Partial(httpx.AsyncByteStream):
            closed = False
            async def __aiter__(self):
                yield b'data: {"type":"delta","delta":"PRIVATE-PARTIAL"}\n\n'
                raise httpx.ReadTimeout("PRIVATE", request=httpx.Request("POST", "https://fixture.invalid"))
            async def aclose(self):
                self.closed = True
        stream, records = Partial(), []
        result = await self.request(
            lambda _: httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=stream),
            observe_failure=records.append,
        )
        self.assertEqual(result[1], "client_timeout")
        self.assertTrue(records[0]["delta_event_seen"])
        self.assertEqual(records[0]["exception_type"], "ReadTimeout")
        self.assertTrue(stream.closed)
        self.assertNotIn("PRIVATE", json.dumps(records))

    async def test_default_tuple_and_callback_error_behavior_remain_stable(self):
        def handler(request):
            raise httpx.PoolTimeout("PRIVATE", request=request)
        original = await self.request(handler)
        def broken(_record):
            raise RuntimeError("PRIVATE observer failure")
        self.assertEqual(await self.request(handler, observe_failure=broken), original)
        self.assertEqual(original, ("en", "client_timeout", None, None, False))
        def cancel(_record):
            raise asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await self.request(handler, observe_failure=cancel)

    async def test_external_cancellation_closes_stream_without_inventing_failure(self):
        entered = asyncio.Event()
        class Pending(httpx.AsyncByteStream):
            closed = False
            async def __aiter__(self):
                entered.set()
                await asyncio.Event().wait()
                yield b"unused"
            async def aclose(self):
                self.closed = True
        stream, records = Pending(), []
        task = asyncio.create_task(self.request(
            lambda _: httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=stream),
            observe_failure=records.append,
        ))
        await asyncio.wait_for(entered.wait(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(stream.closed)
        self.assertEqual(records, [])

    async def test_fixture_evaluator_opt_in_preserves_tallies_and_block_decision(self):
        _, _, cases = evaluation.load_dataset()
        fixtures = {c["prompt"]: c for c in cases}
        def handler(request):
            case = fixtures[json.loads(request.content)["messages"][0]["content"]]
            if case["id"] == "extract-01-en":
                raise httpx.ReadTimeout("PRIVATE-TOKEN", request=request)
            body = "data: " + json.dumps({"type": "delta", "delta": case["expected"]}) + "\n\n"
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"},
                                  text=body + 'data: {"type":"completed"}\n\n')
        async with httpx.AsyncClient(base_url="http://fixture", transport=httpx.MockTransport(handler)) as client:
            common = dict(label="synthetic", revision="a" * 40, environment="protocol-fixture")
            baseline = await evaluation.evaluate(client, **common)
            observed = await evaluation.evaluate(client, **common, failure_diagnostics=True)
        self.assertEqual(baseline["by_language"], observed["by_language"])
        self.assertEqual(baseline["by_category"], observed["by_category"])
        stripped = deepcopy(observed["cases"])
        for row in stripped:
            row.pop("request_failure", None)
        self.assertEqual(baseline["cases"], stripped)
        failed = next(row for row in observed["cases"] if row["id"] == "extract-01-en")
        self.assertEqual(failed["request_failure"]["exception_type"], "ReadTimeout")
        self.assertNotIn("failure_diagnostics", baseline)
        self.assertEqual(observed["failure_diagnostics"], "safe-httpx-failure-v1")
        self.assertEqual(sum("request_failure" in row for row in observed["cases"]), 1)
        self.assertNotIn("PRIVATE", json.dumps(observed))
        decision = assess(observed, dataset_path=evaluation.DATASET, revision="a" * 40,
                          environment="protocol-fixture", max_output_tokens=16,
                          minima={"en": "1", "ar": "1"})
        self.assertEqual(decision["decision"], "block")
        self.assertFalse(decision["by_language"]["en"]["all_requests_completed"])

    async def test_diagnostics_require_a_boolean_opt_in_and_protocol_fixture_declaration(self):
        calls = []
        def handler(request):
            calls.append(request)
            return httpx.Response(500)
        async with httpx.AsyncClient(base_url="http://fixture", transport=httpx.MockTransport(handler)) as client:
            for environment, enabled in (
                ("cpu-model", True), ("operator-approved-endpoint", True),
                ("protocol-fixture", 1), ("protocol-fixture", "true"),
            ):
                with self.subTest(environment=environment, enabled=enabled), self.assertRaises(ValueError):
                    await evaluation.evaluate(client, label="synthetic", revision="a" * 40,
                                              environment=environment, failure_diagnostics=enabled)
        self.assertEqual(calls, [])

    async def test_completed_http_status_and_protocol_error_outcomes_remain_distinct(self):
        records = []
        result = await self.request(lambda _: httpx.Response(503), observe_failure=records.append)
        self.assertEqual(result[1], "http_503")
        self.assertEqual(records, [])
        good = b'data: {"type":"delta","delta":"approved"}\n\ndata: {"type":"completed"}\n\n'
        result = await self.request(
            lambda _: httpx.Response(200, headers={"Content-Type": "text/event-stream"}, content=good),
            observe_failure=records.append,
        )
        self.assertEqual((result[1], result[4]), ("completed", True))
        self.assertEqual(records, [])
        malformed = b'data: {"PRIVATE":"not-exported"}\n\n'
        result = await self.request(
            lambda _: httpx.Response(200, headers={"Content-Type": "text/event-stream"}, content=malformed),
            observe_failure=records.append,
        )
        self.assertEqual(result[1], "transport_or_protocol_error")
        self.assertEqual(records[0]["exception_type"], "KeyError")
        self.assertNotIn("PRIVATE", json.dumps(records))


class FailureDiagnosticCliTests(unittest.TestCase):
    def test_cli_flag_is_forwarded_without_a_network_call(self):
        original = evaluation.run_cli
        run = AsyncMock(return_value={"status": "measured_only"})
        argv = [
            "evaluate", "--label", "synthetic", "--revision", "a" * 40,
            "--environment", "protocol-fixture", "--capture-failure-diagnostics",
        ]
        output = io.StringIO()
        with patch("sys.argv", argv), patch.object(evaluation, "run_cli", run), redirect_stdout(output):
            self.assertEqual(evaluation.main(), 0)
        args = run.call_args.args[0]
        self.assertTrue(args.capture_failure_diagnostics)
        measured = AsyncMock(return_value={"status": "measured_only"})
        with patch.dict(os.environ, {"LOCAL_GATEWAY_TOKEN": "synthetic-token"}), \
                patch.object(evaluation, "evaluate", measured):
            asyncio.run(original(args))
        self.assertTrue(measured.await_args.kwargs["failure_diagnostics"])
        self.assertNotIn("synthetic-token", output.getvalue())
