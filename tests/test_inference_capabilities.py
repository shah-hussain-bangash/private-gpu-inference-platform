import asyncio
import json
import tempfile
import unittest
from pathlib import Path

import httpx

from platform_local.gateway import GenerationRequest, Revision, create_app
from platform_local.managed_gateway import build_managed_gateway
from platform_local.multi_model import MultiModelGateway
from platform_local.operations_store import OperationsStore
from platform_local.release_store import ReleaseStore
from platform_local.vllm_backend import VllmBackend
from platform_local.workloads import SharedWorkloadLimiter, WorkloadLimiter, WorkloadPolicy
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration


HEADERS = {"Authorization": "Bearer app"}
PAYLOAD = {"model": "documents", "messages": [{"role": "user", "content": "مرحبا"}], "max_tokens": 8}


class CountedBackend:
    def __init__(self, name="stable"):
        self.name = name
        self.calls = 0

    async def ready(self):
        return True

    async def count_prompt_tokens(self, request):
        return 10

    async def __call__(self, request):
        self.calls += 1
        yield self.name
        request._usage = {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}
        request._finish_reason = "length"


def policy(**options):
    return WorkloadPolicy(name="documents", subject="app", max_inflight=2,
                          requests_per_minute=100, max_output_tokens=32, **options)


async def enrolled(request):
    request.state.workload_subject = "app"
    return request.headers.get("Authorization") == "Bearer app"


class CapabilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_standard_json_stream_usage_and_model_discovery(self):
        backend = CountedBackend()
        app = create_app("app", backend, public_model="documents")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
            listed = await client.get("/v1/models")
            self.assertEqual(listed.json()["data"][0]["id"], "documents")
            response = await client.post("/v1/chat/completions", json=PAYLOAD)
            body = response.json()
            self.assertEqual(body["choices"][0]["message"]["content"], "stable")
            self.assertEqual(body["choices"][0]["finish_reason"], "length")
            self.assertEqual(body["usage"]["total_tokens"], 12)
            stream = await client.post("/v1/chat/completions", json={**PAYLOAD, "stream": True,
                                                                            "stream_options": {"include_usage": True}})
            frames = [line[6:] for line in stream.text.splitlines() if line.startswith("data: ")]
            self.assertEqual(frames[-1], "[DONE]")
            chunks = [json.loads(frame) for frame in frames[:-1]]
            self.assertEqual(chunks[0]["choices"][0]["delta"], {"role": "assistant"})
            self.assertEqual(chunks[-1]["choices"], [])
            self.assertEqual(chunks[-1]["usage"], body["usage"])
            self.assertEqual({chunk["id"] for chunk in chunks}, {chunks[0]["id"]})
            self.assertEqual((await client.get("/v1/models", headers={"Authorization": "bad"})).status_code, 401)
            self.assertEqual((await client.post("/v1/chat/completions", json={**PAYLOAD, "model": "missing"})).status_code, 404)

    @unittest.skipUnless(__import__("importlib.util").util.find_spec("openai"), "Requires the optional SDK verification tool.")
    async def test_official_client_json_stream_models_and_errors(self):
        from openai import AsyncOpenAI, NotFoundError
        app = create_app("app", CountedBackend(), public_model="documents")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as http_client:
            async with AsyncOpenAI(api_key="app", base_url="http://test/v1", http_client=http_client, max_retries=0) as client:
                response = await client.chat.completions.create(**PAYLOAD)
                self.assertEqual(response.choices[0].message.content, "stable")
                self.assertEqual(response.usage.total_tokens, 12)
                response = await client.chat.completions.create(**{**PAYLOAD, "stream": True,
                                                                  "stream_options": {"include_usage": True}})
                chunks = [item async for item in response]
                self.assertEqual(chunks[-1].usage.total_tokens, 12)
                self.assertEqual((await client.models.list()).data[0].id, "documents")
                self.assertEqual((await client.models.retrieve("documents")).id, "documents")
                with self.assertRaises(NotFoundError):
                    await client.chat.completions.create(**{**PAYLOAD, "model": "missing"})

    async def test_token_reservation_settlement_and_context_rejection(self):
        backend = CountedBackend()
        limiter = WorkloadLimiter([policy(tokens_per_minute=30)])
        app = create_app(backend=backend, authenticate=enrolled, workloads=limiter, public_model="documents",
                         context_limits={"documents": 20})
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
            self.assertEqual((await client.post("/v1/chat/completions", json={**PAYLOAD, "max_tokens": 11})).status_code, 422)
            self.assertEqual((await client.post("/v1/chat/completions", json=PAYLOAD)).status_code, 200)
            # First reservation settles from 18 to 12. A second reservation fits exactly.
            self.assertEqual((await client.post("/v1/chat/completions", json=PAYLOAD)).status_code, 200)
            self.assertEqual((await client.post("/v1/chat/completions", json=PAYLOAD)).status_code, 429)
        self.assertEqual(backend.calls, 2)
        self.assertEqual(limiter.get("app").inflight, 0)

    async def test_daily_only_budget_requires_real_tokenizer_and_enforces_permissions(self):
        backend = CountedBackend()
        limiter = WorkloadLimiter([policy(tokens_per_day=17, allowed_models=["documents"])])
        app = create_app(backend=backend, authenticate=enrolled, workloads=limiter, public_model="documents")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
            self.assertEqual((await client.post("/v1/chat/completions", json=PAYLOAD)).status_code, 429)
            self.assertEqual(backend.calls, 0)
        blocked = WorkloadLimiter([policy(allowed_models=[])])
        app = create_app("app", backend, authenticate=enrolled, workloads=blocked, public_model="documents")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
            self.assertEqual((await client.get("/v1/models")).json()["data"], [])
            self.assertEqual((await client.post("/v1/chat/completions", json=PAYLOAD)).status_code, 403)

    async def test_missing_tokenizer_fails_closed(self):
        async def backend(_request):
            self.fail("generation must not run")
            yield ""
        app = create_app("app", backend, public_model="documents", context_limits={"documents": 100})
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
            self.assertEqual((await client.post("/v1/chat/completions", json=PAYLOAD)).status_code, 503)

    async def test_failed_standard_stream_has_no_success_terminal(self):
        async def backend(_request):
            yield "partial"
            raise ValueError("failure")
        app = create_app("app", backend, public_model="documents")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
            response = await client.post("/v1/chat/completions", json={**PAYLOAD, "stream": True})
        self.assertIn('"code": "backend_failure"', response.text)
        self.assertNotIn("[DONE]", response.text)

    async def test_shared_token_budget_survives_restart_and_serializes_peers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.sqlite"
            store = ReleaseStore(path, "stable", {"stable": "x"})
            first = SharedWorkloadLimiter([policy(tokens_per_minute=30)], store, 10)
            second = SharedWorkloadLimiter([policy(tokens_per_minute=30)], store, 10)
            results = await asyncio.gather(first.admit(first.get("app"), "a", reserved_tokens=20),
                                           second.admit(second.get("app"), "b", reserved_tokens=20))
            self.assertCountEqual([row[0] for row in results], [None, "workload_token_budget_exceeded"])
            accepted = "a" if results[0][0] is None else "b"
            await first.complete(first.get("app"), accepted, actual_tokens=10)
            restarted = SharedWorkloadLimiter([policy(tokens_per_minute=30)], store, 10)
            self.assertEqual(await restarted.admit(restarted.get("app"), "c", reserved_tokens=20), (None, 0))

    async def test_models_have_independent_release_state_and_policy(self):
        async def identity(request, role):
            token = request.headers.get("Authorization", "")
            return "app" if role == "inference" and token == "Bearer app" else (
                "operator" if role == "release" and token == "Bearer ops" else None)
        with tempfile.TemporaryDirectory() as directory:
            apps = {alias: build_managed_gateway(configuration(public_model=alias), Path(directory) / (alias + ".sqlite"),
                                                identity, backend_factory=lambda spec: CountedBackend(spec.name))
                    for alias in ("documents", "assistant")}
            first = apps["documents"].state.release_store
            first.record_validation(0, actor="one", detail={"passed": False, "revision": "candidate"})
            app = MultiModelGateway(apps)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
                self.assertEqual({row["id"] for row in (await client.get("/v1/models")).json()["data"]}, {"documents", "assistant"})
                self.assertEqual((await client.get("/v1/models/documents")).json()["id"], "documents")
                for alias in apps:
                    response = await client.post("/v1/chat/completions", json={**PAYLOAD, "model": alias})
                    self.assertEqual(response.json()["model"], alias)
                for alias, expected in (("documents", 1), ("assistant", 0)):
                    response = await client.get(f"/models/{alias}/internal/releases", headers={"Authorization": "Bearer ops"})
                    self.assertEqual(response.json()["generation"], expected)
                self.assertEqual((await client.post("/v1/chat/completions", json={**PAYLOAD, "messages": []})).status_code, 400)

    async def test_reader_cannot_mutate_and_validator_cannot_promote(self):
        roles = {"reader": "operations", "validator": "validate", "promoter": "promote"}
        async def identity(request, role):
            token = request.headers.get("Authorization", "").removeprefix("Bearer ")
            return token if roles.get(token) == role else None
        with tempfile.TemporaryDirectory() as directory:
            app = build_managed_gateway(configuration(separate_operator_roles=True, independent_promotion=True),
                                        Path(directory) / "state.sqlite", identity,
                                        backend_factory=lambda spec: FixtureRevision(spec.name))
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/internal/operations/overview", headers={"Authorization": "Bearer reader"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual((await client.post("/internal/operations/incidents/00000000000000000000000000000000/acknowledge",
                                                  headers={"Authorization": "Bearer reader"})).status_code, 401)
                response = await client.post("/internal/releases/validate", json={"revision": "candidate"},
                                             headers={"Authorization": "Bearer validator", "X-Release-Generation": "0"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual((await client.post("/internal/releases/promote", json={"revision": "candidate"},
                                                   headers={"Authorization": "Bearer validator", "X-Release-Generation": "1"})).status_code, 403)
                response = await client.post("/internal/releases/promote", json={"revision": "candidate"},
                                             headers={"Authorization": "Bearer promoter", "X-Release-Generation": "1"})
                self.assertEqual(response.status_code, 200)

    async def test_readiness_requires_exact_model_and_usage_is_not_guessed(self):
        paths = []
        def upstream(request):
            paths.append(request.url.path)
            if request.url.path == "/health":
                return httpx.Response(200)
            if request.url.path == "/v1/models":
                return httpx.Response(200, json={"data": [{"id": "wrong"}]})
            if request.url.path == "/tokenize":
                self.assertTrue(json.loads(request.content)["add_generation_prompt"])
                return httpx.Response(200, json={"count": 11})
            raise AssertionError("unexpected request")
        backend = VllmBackend("https://private.example", "expected", transport=httpx.MockTransport(upstream))
        self.assertFalse(await backend.ready())
        self.assertEqual(paths, ["/health", "/v1/models"])
        self.assertEqual(await backend.count_prompt_tokens(GenerationRequest.model_validate(PAYLOAD)), 11)

    async def test_persistent_metrics_deduplicate_and_survive_reopen(self):
        from platform_local.gateway import Observation
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.sqlite"
            store = OperationsStore(ReleaseStore(path, "stable", {"stable": "x"}))
            item = Observation("one", "stable", "completed", False, 35, 10,
                               usage={"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12})
            store.observe(item)
            store.observe(item)
            reopened = OperationsStore(ReleaseStore(path, "stable", {"stable": "x"}))
            output = reopened.cumulative_metrics()
            self.assertIn('gpuops_requests_total{outcome="completed"} 1.0', output)
            self.assertIn('gpuops_tokens_total{kind="prompt"} 10.0', output)
            self.assertIn('gpuops_duration_milliseconds_bucket{le="50"} 1.0', output)
            self.assertIn('gpuops_duration_milliseconds_bucket{le="25"} 0', output)

    async def test_vllm_preserves_measured_usage_and_length_finish(self):
        def upstream(request):
            payload = json.loads(request.content)
            self.assertEqual(payload["stream_options"], {"include_usage": True})
            frames = [
                {"choices": [{"index": 0, "delta": {"content": "نعم"}, "finish_reason": None}]},
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "length"}]},
                {"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}},
            ]
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"},
                                  content="".join("data: " + json.dumps(frame) + "\n\n" for frame in frames) + "data: [DONE]\n\n")
        backend = VllmBackend("https://private.example", "expected", transport=httpx.MockTransport(upstream))
        app = create_app("app", backend, public_model="documents")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
            response = await client.post("/v1/chat/completions", json=PAYLOAD)
        self.assertEqual(response.json()["usage"]["total_tokens"], 12)
        self.assertEqual(response.json()["choices"][0]["finish_reason"], "length")

    async def test_same_subject_cannot_validate_and_promote_or_start_canary(self):
        async def identity(request, role):
            return "same-subject" if role == "release" else None
        with tempfile.TemporaryDirectory() as directory:
            app = build_managed_gateway(configuration(independent_promotion=True, canary={"max_percent": 5}),
                                        Path(directory) / "state.sqlite", identity,
                                        backend_factory=lambda spec: FixtureRevision(spec.name))
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                self.assertEqual((await client.post("/internal/releases/validate", json={"revision": "candidate"},
                                                   headers={"X-Release-Generation": "0"})).status_code, 200)
                self.assertEqual((await client.post("/internal/releases/promote", json={"revision": "candidate"},
                                                   headers={"X-Release-Generation": "1"})).status_code, 403)
                self.assertEqual((await client.post("/internal/releases/canary", json={"revision": "candidate", "percent": 5},
                                                   headers={"X-Release-Generation": "1"})).status_code, 403)
            self.assertEqual(app.state.release_store.status()["active"], "stable")

    async def test_named_alias_evaluator_and_legacy_collectors_use_same_policy(self):
        from platform_local.benchmark import sample
        limiter = WorkloadLimiter([policy(allowed_models=["documents"])])
        backend = CountedBackend()
        app = create_app(backend=backend, authenticate=enrolled, workloads=limiter, public_model="documents")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=HEADERS) as client:
            outcome = await sample(client, ("en", "fixture", "stable"), model="documents")
            self.assertEqual(outcome[1], "completed")
            self.assertTrue(outcome[-1])
            response = await client.post("/v1/chat/completions", json={**PAYLOAD, "model": "local-test"})
            self.assertEqual(response.json()["result"], "stable")
