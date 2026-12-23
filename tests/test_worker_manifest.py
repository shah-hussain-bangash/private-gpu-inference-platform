"""Offline synthetic artifacts and HTTP fixtures; no model load or independent labels."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx
from pydantic import ValidationError

from platform_local.gateway import GenerationRequest
from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.vllm_backend import VllmBackend, WORKER_IDENTITY_HEADER
from platform_local.worker_manifest import GenerationProfile, WorkerManifest, WorkerManifestRef, canonical_bytes
from rehearsal.model_manifest import model_manifest
from rehearsal.worker_manifest import build_manifest
from test_gateway import PAYLOAD
from test_operations_platform import configuration
from test_vllm_backend import frame

IMAGE = "registry.example/worker@sha256:" + "b" * 64
PROFILE = dict(context_window_tokens=1024, max_output_tokens=16, temperature=0.0, top_p=1.0, seed=0)


class WorkerManifestTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.model = self.root / "staged"; self.model.mkdir()
        for name, value in {"config.json": b"{}", "weights.safetensors": b"synthetic weights, not a model",
                            "tokenizer.json": b"{}", "tokenizer_config.json": b"{}"}.items():
            (self.model / name).write_bytes(value)
        self.model_file = self.root / "model.json"
        self.model_file.write_text(json.dumps(model_manifest(self.model, IMAGE)), encoding="utf-8")
        self.prompt = self.root / "prompt.txt"; self.prompt.write_text("Synthetic bilingual prompt. اصطناعي", encoding="utf-8")
        self.profile_file = self.root / "profile.json"; self.profile_file.write_text(json.dumps(PROFILE))
        self.manifest = self.build()
        self.worker_file = self.root / "worker.json"
        self.worker_file.write_bytes(canonical_bytes(self.manifest.model_dump()) + b"\n")

    def build(self):
        return build_manifest(self.model, self.model_file, self.prompt, "test", PROFILE)

    def config(self, **changes):
        config = configuration(context_window_tokens=1024, max_output_tokens=16,
            worker_identity={"stable": self.manifest.identity()},
            worker_manifests={"stable": {"path": str(self.worker_file)}})
        config.revisions[0].model_digest = self.manifest.model_manifest_sha256
        config.revisions[0].runtime_digest = IMAGE.split("@", 1)[1]
        for key, value in changes.items():
            setattr(config, key, value)
        return config

    def app(self, config=None, handler=None):
        handler = handler or (lambda _: httpx.Response(503))
        return build_managed_gateway(config or self.config(), self.root / "state.sqlite",
            LocalIdentity("app-test", "operator-test"),
            backend_factory=lambda spec: VllmBackend(spec.origin, spec.served_model, transport=httpx.MockTransport(handler)))

    def test_deterministic_manifest_binds_verified_artifacts_prompt_and_runtime(self):
        self.assertEqual(self.build(), self.manifest)
        self.assertEqual(self.manifest.model_manifest_sha256, "sha256:" + sha256(self.model_file.read_bytes()).hexdigest())
        self.assertEqual(self.manifest.prompt_sha256, "sha256:" + sha256(self.prompt.read_bytes()).hexdigest())
        raw = json.dumps(self.manifest.model_dump(), indent=4).encode()
        self.worker_file.write_bytes(raw)
        self.assertEqual(WorkerManifestRef(path=str(self.worker_file)).load(self.manifest.identity()), self.manifest)
        self.assertNotIn(str(self.root), raw.decode())
        self.assertEqual(self.manifest.scope, "offline-artifact-verification")

    def test_weight_and_tokenizer_drift_refused(self):
        for name in ("weights.safetensors", "tokenizer.json"):
            with self.subTest(name=name):
                path = self.model / name; old = path.read_bytes(); path.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "Staged artifacts differ"):
                    self.build()
                path.write_bytes(old)

    def test_missing_tokenizer_refused_even_with_updated_model_manifest(self):
        (self.model / "tokenizer.json").unlink()
        self.model_file.write_text(json.dumps(model_manifest(self.model, IMAGE)))
        with self.assertRaisesRegex(ValueError, "tokenizer"):
            self.build()

    def test_ambiguous_extra_and_nonfinite_inputs_refused(self):
        original = self.worker_file.read_bytes()
        for raw in (original.replace(b'"schema_version":1', b'"schema_version":1,"schema_version":1'),
                    original.replace(b'"seed":0', b'"seed":NaN'), original + b"{}"):
            self.worker_file.write_bytes(raw)
            with self.assertRaises(ValueError):
                WorkerManifestRef(path=str(self.worker_file)).load(self.manifest.identity())
        bad = self.manifest.model_dump(); bad["loaded_and_accepted"] = True
        with self.assertRaises(ValidationError):
            WorkerManifest.model_validate(bad)
        bad = self.manifest.model_dump(); bad["schema_version"] = True
        with self.assertRaises(ValidationError):
            WorkerManifest.model_validate(bad)

    def test_profile_validation_refuses_coercion_overflow_and_bad_context(self):
        for key, value in (("seed", True), ("max_output_tokens", "16"), ("temperature", float("inf")),
                           ("top_p", float("nan")), ("context_window_tokens", 1)):
            with self.subTest(key=key), self.assertRaises(ValidationError):
                GenerationProfile.model_validate({**PROFILE, key: value})

    def test_empty_invalid_and_oversize_prompt_refused(self):
        for raw in (b"", b"  ", b"\xff", b"a" * (1024 * 1024 + 1)):
            self.prompt.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.build()

    def test_manifest_pin_mismatch_and_oversize_refused(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            WorkerManifestRef(path=str(self.worker_file)).load("sha256:" + "0" * 64)
        self.worker_file.write_bytes(b" " * 65537)
        with self.assertRaisesRegex(ValueError, "byte limit"):
            WorkerManifestRef(path=str(self.worker_file)).load(self.manifest.identity())

    def test_relative_and_checkout_manifest_paths_refused(self):
        for path in ("relative.json", str(Path(__file__).resolve())):
            with self.subTest(path=path), self.assertRaises(ValueError):
                WorkerManifestRef(path=path)
        with self.assertRaises(ValidationError):
            configuration(worker_manifests={"stable": {"path": str(self.worker_file)}})

    def test_model_manifest_reread_detects_drift_during_scan(self):
        raw = self.model_file.read_bytes()
        from rehearsal import worker_manifest as builder
        real_reader = builder.read_bounded
        calls = 0
        def reader(path, limit):
            nonlocal calls
            if path == self.model_file:
                calls += 1
                return raw if calls == 1 else raw + b" "
            return real_reader(path, limit)
        with patch.object(builder, "read_bounded", side_effect=reader):
            with self.assertRaisesRegex(ValueError, "changed while"):
                self.build()

    def test_catalog_mismatches_fail_before_database_or_backend_creation(self):
        for field, value in (("model_digest", "sha256:" + "c" * 64), ("runtime_digest", "sha256:" + "c" * 64),
                             ("served_model", "different"), ("context_window_tokens", 2048), ("max_output_tokens", 32)):
            with self.subTest(field=field):
                config = self.config()
                target = config if field in {"context_window_tokens", "max_output_tokens"} else config.revisions[0]
                setattr(target, field, value)
                with self.assertRaisesRegex(ValueError, "differs from"):
                    build_managed_gateway(config, self.root / "state.sqlite", LocalIdentity("app-test", "operator-test"),
                        backend_factory=lambda _: self.fail("Backend must not be created"))
                self.assertFalse((self.root / "state.sqlite").exists())

    async def test_manifest_profile_installed_and_seed_forwarded(self):
        calls = []
        def handler(request):
            calls.append(json.loads(request.content))
            return httpx.Response(200, headers={WORKER_IDENTITY_HEADER: self.manifest.identity(),
                "Content-Type": "text/event-stream"}, content=frame("synthetic") + frame(finished="stop") + b"data: [DONE]\n\n")
        app = self.app(handler=handler)
        backend = app.state.serving_backends[0]
        request = GenerationRequest.model_validate({**PAYLOAD, "max_tokens": 16})
        self.assertEqual([part async for part in backend(request)], ["synthetic"])
        self.assertEqual(calls[0]["seed"], 0)
        self.assertEqual(calls[0]["max_tokens"], 16)
        self.assertIsNone(app.state.serving_backends[1].generation_profile)

    async def test_incompatible_requests_refused_before_any_http(self):
        calls = []
        backend = self.app(handler=lambda req: calls.append(req)).state.serving_backends[0]
        for values in (dict(max_tokens=17), dict(max_tokens=16, temperature=0.2), dict(max_tokens=16, top_p=0.5)):
            request = GenerationRequest.model_validate({**PAYLOAD, **values})
            with self.assertRaisesRegex(ValueError, "generation profile"):
                await backend.count_prompt_tokens(request)
            with self.assertRaisesRegex(ValueError, "generation profile"):
                _ = [part async for part in backend(request)]
        self.assertEqual(calls, [])

    def test_cli_build_and_changed_artifact_exit_codes(self):
        command = [sys.executable, "-m", "rehearsal.worker_manifest", str(self.model), "--model-manifest", str(self.model_file),
                   "--prompt", str(self.prompt), "--served-model", "test", "--generation-profile", str(self.profile_file)]
        result = subprocess.run(command, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(WorkerManifest.model_validate(json.loads(result.stdout)), self.manifest)
        self.assertIn(self.manifest.identity(), result.stderr.decode())
        (self.model / "weights.safetensors").write_bytes(b"changed")
        failed = subprocess.run(command, capture_output=True, timeout=15)
        self.assertEqual(failed.returncode, 2)
        self.assertEqual(failed.stdout, b"")
        self.assertNotIn(str(self.root), failed.stderr.decode())

    def test_prompt_change_produces_distinct_identity_without_quality_acceptance(self):
        self.prompt.write_text("different synthetic prompt", encoding="utf-8")
        new = self.build()
        self.assertNotEqual(new.identity(), self.manifest.identity())
        self.assertEqual(new.scope, "offline-artifact-verification")


if __name__ == "__main__":
    unittest.main()
