"""Synthetic HTTP responses test consistency; no worker/model attestation."""
import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from pathlib import Path
import tempfile
import unittest

import httpx
from pydantic import ValidationError

from platform_local.gateway import GenerationRequest, create_app
from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.vllm_backend import VllmBackend, WORKER_IDENTITY_HEADER
from rehearsal.operations_demo import FixtureRevision
from test_gateway import HEADERS, PAYLOAD, TOKEN, client_for
from test_operations_platform import configuration, OPS_HEADERS
from test_vllm_backend import frame, FragmentedStream

PIN = "sha256:" + "a" * 64
OTHER = "sha256:" + "b" * 64


class WorkerIdentityTests(unittest.IsolatedAsyncioTestCase):
    def backend(self, handler, expected=PIN):
        return VllmBackend("http://127.0.0.1:8801", "test",
                           transport=httpx.MockTransport(handler), expected_worker_identity=expected)

    def request(self):
        return GenerationRequest.model_validate({**PAYLOAD, "max_tokens": 1})

    async def test_matching_readiness_checks_both_responses(self):
        paths = []
        def handler(request):
            paths.append(request.url.path)
            return httpx.Response(200, headers={WORKER_IDENTITY_HEADER: PIN}, json={"data": [{"id": "test"}]})
        self.assertTrue(await self.backend(handler).ready())
        self.assertEqual(paths, ["/health", "/v1/models"])

    async def test_readiness_refuses_missing_wrong_duplicate_and_combined_headers(self):
        for path in ("/health", "/v1/models"):
            for headers in ([], [(WORKER_IDENTITY_HEADER, OTHER)],
                            [(WORKER_IDENTITY_HEADER, PIN)] * 2,
                            [(WORKER_IDENTITY_HEADER, PIN + ", " + PIN)]):
                with self.subTest(path=path, headers=headers):
                    def handler(request):
                        return httpx.Response(200, headers=headers if request.url.path == path else {WORKER_IDENTITY_HEADER: PIN},
                                              json={"data": [{"id": "test"}]})
                    self.assertFalse(await self.backend(handler).ready())

    async def test_matching_pin_does_not_replace_model_name_check(self):
        backend = self.backend(lambda _: httpx.Response(200, headers={WORKER_IDENTITY_HEADER: PIN},
                                                       json={"data": [{"id": "wrong"}]}))
        self.assertFalse(await backend.ready())

    async def test_tokenization_requires_identity_before_reading_result(self):
        for pin in (None, OTHER, PIN):
            with self.subTest(pin=pin):
                headers = {WORKER_IDENTITY_HEADER: pin} if pin else {}
                backend = self.backend(lambda _: httpx.Response(200, headers=headers, json={"count": 2}))
                if pin == PIN:
                    self.assertEqual(await backend.count_prompt_tokens(self.request()), 2)
                else:
                    with self.assertRaisesRegex(ValueError, "worker identity"):
                        await backend.count_prompt_tokens(self.request())

    async def test_generation_rechecks_after_successful_readiness(self):
        streams = []
        pin = PIN
        def handler(request):
            if request.url.path != "/v1/chat/completions":
                return httpx.Response(200, headers={WORKER_IDENTITY_HEADER: PIN}, json={"data": [{"id": "test"}]})
            stream = FragmentedStream(frame("must not escape") + frame(finished="stop") + b"data: [DONE]\n\n")
            streams.append(stream)
            return httpx.Response(200, headers={WORKER_IDENTITY_HEADER: pin, "Content-Type": "text/event-stream"}, stream=stream)
        backend = self.backend(handler)
        self.assertTrue(await backend.ready())
        pin = OTHER
        chunks = []
        with self.assertRaisesRegex(ValueError, "worker identity"):
            async for chunk in backend(self.request()):
                chunks.append(chunk)
        self.assertEqual(chunks, [])
        self.assertTrue(streams[0].closed)
        self.assertIsNone(self.request()._usage)

    async def test_matching_generation_preserves_output_and_usage(self):
        usage = {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3}
        payload = frame("نعم") + frame(finished="stop")
        payload += ("data: " + json.dumps({"choices": [], "usage": usage}) + "\n\n").encode() + b"data: [DONE]\n\n"
        backend = self.backend(lambda _: httpx.Response(200, headers={WORKER_IDENTITY_HEADER: PIN,
                            "Content-Type": "text/event-stream"}, content=payload))
        request = self.request()
        self.assertEqual([chunk async for chunk in backend(request)], ["نعم"])
        self.assertEqual(request._usage, usage)
        self.assertEqual(request._finish_reason, "stop")

    async def test_gateway_records_failure_without_leaking_answer_or_identity(self):
        backend = self.backend(lambda _: httpx.Response(200, headers={WORKER_IDENTITY_HEADER: OTHER,
            "Content-Type": "text/event-stream"}, content=frame("secret fixture answer")))
        async with client_for(create_app(TOKEN, backend)) as client:
            response = await client.post("/v1/chat/completions", headers=HEADERS,
                                         json={**PAYLOAD, "stream": True, "max_tokens": 1})
        self.assertIn('"type": "backend_failure"', response.text)
        self.assertNotIn("secret fixture answer", response.text)
        self.assertNotIn(OTHER, response.text)
        self.assertNotIn('"type": "completed"', response.text)

    async def test_unconfigured_backend_keeps_legacy_behavior(self):
        backend = self.backend(lambda _: httpx.Response(200, json={"data": [{"id": "test"}]}), expected=None)
        self.assertTrue(await backend.ready())

    async def test_real_loopback_http_rechecks_each_generation_response(self):
        state = {"pin": PIN}
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass
            def do_GET(self):
                self.reply(json.dumps({"data": [{"id": "test"}]}).encode(), "application/json")
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", "0")))
                self.reply(frame("synthetic") + frame(finished="stop") + b"data: [DONE]\n\n", "text/event-stream")
            def reply(self, body, content_type):
                self.send_response(200)
                self.send_header(WORKER_IDENTITY_HEADER, state["pin"])
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            backend = VllmBackend(f"http://127.0.0.1:{server.server_port}", "test", expected_worker_identity=PIN)
            self.assertTrue(await backend.ready())
            self.assertEqual([part async for part in backend(self.request())], ["synthetic"])
            state["pin"] = OTHER
            with self.assertRaisesRegex(ValueError, "worker identity"):
                _ = [part async for part in backend(self.request())]
        finally:
            await asyncio.to_thread(server.shutdown)
            server.server_close()
            await asyncio.to_thread(thread.join, 2)
            self.assertFalse(thread.is_alive())

    async def test_pin_changes_policy_without_changing_persisted_revision_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            policies = []
            for pins in ({}, {"stable": PIN}, {"stable": OTHER}, {"stable": PIN}):
                config = configuration(worker_identity=pins)
                def factory(spec):
                    return VllmBackend(spec.origin, spec.served_model,
                        transport=httpx.MockTransport(lambda _: httpx.Response(503)))
                app = build_managed_gateway(config, Path(temp) / "state.sqlite",
                    LocalIdentity("app-test", "operator-test"), backend_factory=factory)
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://fixture") as client:
                    result = (await client.get("/internal/releases", headers=OPS_HEADERS)).raise_for_status().json()
                policies.append(result["policy"])
                self.assertEqual(result["active"], "stable")
                self.assertIsNone(result["approval"])
            self.assertEqual(len(set(policies)), 3)
            self.assertEqual(policies[1], policies[3])

    async def test_changed_pin_revokes_protocol_approval_after_reopen_before_readiness(self):
        # Direct trusted-store protocol fixture; this is not a quality-approved model.
        with tempfile.TemporaryDirectory() as temp:
            calls = []
            def factory(spec):
                def handler(request):
                    calls.append(request.url.path)
                    return httpx.Response(503)
                return VllmBackend(spec.origin, spec.served_model, transport=httpx.MockTransport(handler))
            db = Path(temp) / "state.sqlite"
            identity = LocalIdentity("app-test", "operator-test")
            app = build_managed_gateway(configuration(worker_identity={"candidate": PIN}), db, identity, backend_factory=factory)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://fixture") as client:
                policy = (await client.get("/internal/releases", headers=OPS_HEADERS)).json()["policy"]
            store = app.state.release_store
            store.record_validation(0, actor="synthetic protocol", detail={"passed": True,
                "revision": "candidate", "policy": policy, "fingerprint": store.revisions["candidate"]})
            app = build_managed_gateway(configuration(worker_identity={"candidate": OTHER}), db, identity, backend_factory=factory)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://fixture") as client:
                response = await client.post("/internal/releases/promote", json={"revision": "candidate"},
                    headers={**OPS_HEADERS, "X-Release-Generation": "1"})
            self.assertEqual(response.status_code, 409)
            state = app.state.release_store.status()
            self.assertEqual(state["active"], "stable")
            self.assertEqual(state["generation"], 2)
            self.assertIsNone(state["approval"])
            self.assertEqual(calls, [])

    def test_invalid_pin_and_unknown_revision_fail_configuration(self):
        for pin in ("", "a" * 64, "sha256:" + "A" * 64, OTHER + "x"):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                self.backend(lambda _: None, expected=pin)
        with self.assertRaises(ValidationError):
            configuration(worker_identity={"missing": PIN})

    def test_managed_factory_requires_real_unshared_http_backend_before_database_creation(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "state.sqlite"
            for backend in (FixtureRevision("stable"), self.backend(lambda _: None)):
                with self.subTest(backend=type(backend).__name__), self.assertRaises(ValueError):
                    build_managed_gateway(configuration(worker_identity={"stable": PIN}), db,
                        LocalIdentity("app-test", "operator-test"), backend_factory=lambda _: backend)
                self.assertFalse(db.exists())

    def test_managed_factory_captures_pin_without_mutating_caller(self):
        with tempfile.TemporaryDirectory() as temp:
            config = configuration(worker_identity={"stable": PIN})
            def factory(spec):
                return VllmBackend(spec.origin, spec.served_model, transport=httpx.MockTransport(lambda _: httpx.Response(503)))
            app = build_managed_gateway(config, Path(temp) / "state.sqlite", LocalIdentity("app-test", "operator-test"), backend_factory=factory)
            config.worker_identity["stable"] = OTHER
            self.assertEqual(app.state.serving_backends[0].expected_worker_identity, PIN)
            self.assertIsNone(app.state.serving_backends[1].expected_worker_identity)


if __name__ == "__main__":
    unittest.main()
