"""Single-store independent fence with real SQLite faults; all inference is fixture-only."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx

from platform_local import release_evidence as binding
from platform_local.evidence_fence import EvidenceFenceRef, LocalEvidenceFence, initialize, main
from platform_local.managed_gateway import PlatformConfig, build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from rehearsal.evaluate import DATASETS
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration, APP_HEADERS, OPS_HEADERS


class CountedFixture(FixtureRevision):
    def __init__(self):
        super().__init__("stable"); self.ready_calls = 0; self.generations = 0
    async def ready(self):
        self.ready_calls += 1
        return await super().ready()
    async def __call__(self, request):
        self.generations += 1
        async for part in super().__call__(request):
            yield part


def fresh_process_probe(root_text, action):
    root = Path(root_text)
    binding.ROOT = root / "sources"
    DATASETS["bilingual-holdout-v1"] = root / "legacy.json"
    config = PlatformConfig.model_validate(json.loads((root / "config.json").read_text()))
    backends = {name: CountedFixture() for name in ("stable", "candidate", "regressed")}
    app = build_managed_gateway(config, root / "state.sqlite", LocalIdentity("app-test", "operator-test"),
                                backend_factory=lambda spec: backends[spec.name])
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://fixture") as client:
            state = app.state.release_store.status()
            current_policy = (await client.get("/internal/releases", headers=OPS_HEADERS)).json()["policy"]
            reference = state.get("approval") or {}
            current_binding = binding.EvaluationBinding(DATASETS["bilingual-holdout-v1"], binding.sha256((root / "legacy.json").read_bytes()).hexdigest()).pinned
            stored_binding = reference.get("quality_evidence", {}).get("binding", {})
            if action == "promote":
                response = await client.post("/internal/releases/promote", json={"revision": "candidate"},
                    headers={**OPS_HEADERS, "X-Release-Generation": str(state["generation"])})
            else:
                with patch("platform_local.managed_gateway.canary_bucket", return_value=0):
                    response = await client.post("/v1/chat/completions", headers=APP_HEADERS, json={
                        "model": "local-test", "messages": [{"role": "user", "content": "synthetic probe"}], "max_tokens": 1})
            final = app.state.release_store.status()
            print(json.dumps(dict(http_status=response.status_code, response_revision=response.headers.get("X-Model-Revision"),
                error_category=response.json().get("error",{}).get("category"),
                active=final["active"], generation=final["generation"], approval_present=final["approval"] is not None,
                canary_present=final["canary"] is not None, candidate_readiness_calls=backends["candidate"].ready_calls,
                candidate_generations=backends["candidate"].generations, policy_matches=reference.get("policy")==current_policy,
                binding_matches=stored_binding==current_binding,
                fence_ceiling=LocalEvidenceFence(config.evidence_fence.path, root / "state.sqlite").ceiling() if config.evidence_fence else None)))
    asyncio.run(run())


class FenceJournalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); self.path = self.root / "fence.sqlite"; self.state = self.root / "release.sqlite"
        self.fence = initialize(self.path, self.state)

    def test_initialize_is_exclusive_and_binding_is_specific(self):
        self.assertEqual(self.fence.ceiling(), -1)
        self.fence.block(2)
        with self.assertRaises(FileExistsError):
            initialize(self.path, self.state)
        with self.assertRaises(ValueError):
            LocalEvidenceFence(self.path, self.root / "different.sqlite")
        self.assertEqual(LocalEvidenceFence(self.path, self.state).ceiling(), 2)
        self.assertFalse(self.state.exists())

    def test_generation_ceiling_is_monotonic_and_concurrent(self):
        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(self.fence.block, [7, 2, 5, 1]))
        self.fence.block(2)
        self.assertEqual(LocalEvidenceFence(self.path, self.state).ceiling(), 7)
        with self.assertRaises(ValueError):
            self.fence.assert_allowed(7)
        self.fence.assert_allowed(8)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fence_events").fetchone()[0], 4)
        for value in (True, -1, 2**63, "8"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.fence.block(value)

    def test_fence_event_fault_rolls_back_ceiling_and_retry_persists(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER fault BEFORE INSERT ON fence_events BEGIN SELECT RAISE(ABORT,'fixture'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.fence.block(4)
        self.assertEqual(LocalEvidenceFence(self.path, self.state).ceiling(), -1)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TRIGGER fault")
        self.fence.block(4); self.fence.block(4)
        self.assertEqual(LocalEvidenceFence(self.path, self.state).ceiling(), 4)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fence_events").fetchone()[0], 1)

    def test_missing_corrupt_relative_and_checkout_paths_refused_without_reset(self):
        missing = self.root / "missing.sqlite"
        with self.assertRaises(sqlite3.Error):
            LocalEvidenceFence(missing, self.state)
        self.assertFalse(missing.exists())
        bad = self.root / "corrupt.sqlite"; bad.write_bytes(b"not a database")
        with self.assertRaises(sqlite3.Error):
            LocalEvidenceFence(bad, self.state)
        self.assertEqual(bad.read_bytes(), b"not a database")
        for value in ("relative.sqlite", str(Path(__file__).resolve())):
            with self.assertRaises(ValueError):
                EvidenceFenceRef(path=value)

    def test_same_file_and_leaf_symlink_are_refused(self):
        with self.assertRaises(ValueError):
            LocalEvidenceFence(self.path, self.path)
        link = self.root / "link.sqlite"
        try:
            link.symlink_to(self.path)
        except OSError:
            self.skipTest("Symlink creation unavailable.")
        with self.assertRaises(ValueError):
            LocalEvidenceFence(link, self.state)
        with self.assertRaises(ValueError):
            initialize(link, self.state)

    def test_new_journal_identity_cannot_silently_replace_open_fence(self):
        replacement = initialize(self.root / "second.sqlite", self.state)
        self.assertNotEqual(self.fence.policy_binding(), replacement.policy_binding())
        replacement.path.replace(self.path)
        with self.assertRaisesRegex(ValueError, "identity changed"):
            self.fence.ceiling()

    def test_inspect_in_separate_process_and_sanitized_cli_failure(self):
        self.fence.block(6)
        response = subprocess.run([sys.executable, "-m", "platform_local.evidence_fence", "inspect",
            "--path", str(self.path), "--release-state", str(self.state)], capture_output=True, timeout=15)
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertEqual(json.loads(response.stdout)["blocked_through"], 6)
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["initialize", "--path", str(self.path), "--release-state", str(self.state)]), 2)
        self.assertNotIn(str(self.root), output.getvalue())
        self.assertEqual(self.fence.ceiling(), 6)


class FenceGatewayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); self.state = self.root / "state.sqlite"; self.path = self.root / "fence.sqlite"
        self.dataset = self.root / "legacy.json"; self.original = DATASETS["bilingual-holdout-v1"].read_bytes()
        self.dataset.write_bytes(self.original)
        self.sources = self.root / "sources"
        for name in binding.SOURCE_FILES:
            path = self.sources / name; path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((binding.ROOT / name).read_bytes())
        for context in (patch.object(binding, "ROOT", self.sources), patch.dict(DATASETS, {"bilingual-holdout-v1": self.dataset})):
            context.start(); self.addCleanup(context.stop)
        self.fence = initialize(self.path, self.state)
        self.backends = {name: CountedFixture() for name in ("stable", "candidate", "regressed")}

    def build(self, *, fenced=True, **options):
        config = configuration(evidence_fence={"path": str(self.path)} if fenced else None, **options)
        (self.root / "config.json").write_text(json.dumps(config.model_dump()))
        self.app = build_managed_gateway(config, self.state, LocalIdentity("app-test", "operator-test"),
                                        backend_factory=lambda spec: self.backends[spec.name])
        self.store = self.app.state.release_store
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://fixture")
        self.addAsyncCleanup(self.client.aclose)

    async def release(self, action, revision="candidate", **fields):
        return await self.client.post("/internal/releases/" + action, json={"revision": revision, **fields},
            headers={**OPS_HEADERS, "X-Release-Generation": str(self.store.status()["generation"])})

    async def approve(self):
        response = await self.release("validate")
        self.assertEqual(response.status_code, 200, response.text)

    def fault(self, *, journal=False):
        with self.store.write() as db:
            db.execute("CREATE TRIGGER audit_fault BEFORE INSERT ON release_events WHEN NEW.action='evidence_invalidated' "
                       "BEGIN SELECT RAISE(ABORT,'fixture audit failure'); END")
        if journal:
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("CREATE TRIGGER fence_fault BEFORE INSERT ON fence_events BEGIN SELECT RAISE(ABORT,'fixture'); END")

    async def child(self, action):
        command = [sys.executable, "-c", "import sys;sys.path.insert(0,'tests');from test_evidence_fence import fresh_process_probe;fresh_process_probe(sys.argv[1],sys.argv[2])",
                   str(self.root), action]
        response = await asyncio.to_thread(subprocess.run, command, capture_output=True, timeout=20)
        self.assertEqual(response.returncode, 0, response.stderr.decode())
        self.probe_result = json.loads(response.stdout)
        self.assertTrue(self.probe_result["policy_matches"], self.probe_result)
        self.assertTrue(self.probe_result["binding_matches"], self.probe_result)
        return self.probe_result

    async def infer(self):
        with patch("platform_local.managed_gateway.canary_bucket", return_value=0):
            return await self.client.post("/v1/chat/completions", headers=APP_HEADERS, json={
                "model": "local-test", "messages": [{"role": "user", "content": "synthetic probe"}], "max_tokens": 1})

    async def test_equivalent_json_reload_keeps_release_policy(self):
        self.build(); await self.approve()
        result = await self.child("promote")
        self.assertTrue(result["policy_matches"], result)
        self.assertTrue(result["binding_matches"], result)
        self.assertEqual(result["http_status"], 200, result)

    async def test_restart_retains_hold_after_audit_failure_and_restored_bytes(self):
        self.build(); await self.approve(); self.fault()
        before = self.store.status()
        self.dataset.write_bytes(self.original + b"\n")
        self.assertEqual((await self.release("promote")).status_code, 503)
        pending = self.store.status()
        self.assertIn("evidence_check_pending", pending["approval"])
        self.assertEqual({**pending, "approval": before["approval"]}, before)
        self.assertEqual(self.fence.ceiling(), 1)
        self.dataset.write_bytes(self.original)
        result = await self.child("promote")
        self.assertEqual(result["http_status"], 409)
        self.assertEqual(result["error_category"], "candidate_evidence_check_pending")
        self.assertEqual(result["active"], "stable")
        self.assertEqual(result["candidate_readiness_calls"], 0)
        self.assertEqual(result["candidate_generations"], 0)
        self.assertTrue(result["approval_present"])
        self.assertEqual(result["generation"], 1)

    async def test_fenced_canary_falls_back_after_real_process_recreation(self):
        self.build(canary={"max_percent": 25, "minimum_samples": 5}); await self.approve()
        (await self.release("canary", percent=5)).raise_for_status(); self.fault()
        self.dataset.write_bytes(self.original + b"\n")
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "stable")
        self.assertEqual(self.fence.ceiling(), 2)
        self.dataset.write_bytes(self.original)
        result = await self.child("infer")
        self.assertEqual(result["response_revision"], "stable")
        self.assertEqual(result["candidate_generations"], 0)
        self.assertTrue(result["canary_present"])

    async def test_fresh_validation_advances_generation_and_rollback_remains_available(self):
        self.build(); await self.approve(); self.fault()
        self.dataset.write_bytes(self.original + b"\n"); await self.release("promote")
        self.dataset.write_bytes(self.original)
        with self.store.write() as db: db.execute("DROP TRIGGER audit_fault")
        self.assertEqual((await self.release("promote")).status_code, 409)
        self.assertEqual(self.store.status()["generation"], 2)
        self.assertIsNone(self.store.status()["approval"])
        await self.approve(); self.assertEqual(self.store.status()["generation"], 3)
        (await self.release("promote")).raise_for_status()
        self.assertEqual(self.store.status()["active"], "candidate")
        self.path.unlink()  # Only this fixture's independent file; no existing service state.
        (await self.release("rollback", revision="stable")).raise_for_status()
        self.assertEqual(self.store.status()["active"], "stable")
        self.assertEqual(self.store.status()["generation"], 5)

    async def test_default_primary_intent_blocks_restart_without_independent_fence(self):
        self.build(fenced=False); await self.approve(); self.fault()
        self.dataset.write_bytes(self.original + b"\n"); await self.release("promote")
        self.dataset.write_bytes(self.original)
        result = await self.child("promote")
        self.assertEqual(result["http_status"], 409, result)
        self.assertEqual(result["active"], "stable")

    async def test_simultaneous_fence_and_audit_failure_retains_primary_intent_after_restart(self):
        self.build(canary={"max_percent": 25, "minimum_samples": 5}); await self.approve()
        (await self.release("canary", percent=5)).raise_for_status(); self.fault(journal=True)
        self.dataset.write_bytes(self.original + b"\n")
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "stable")
        self.assertEqual(self.fence.ceiling(), -1)
        self.dataset.write_bytes(self.original)
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "stable")
        result = await self.child("infer")
        self.assertEqual(result["response_revision"], "stable", result)
        self.assertEqual(result["candidate_generations"], 0)

    async def test_missing_fence_refuses_startup_without_creating_state_and_shared_mode_refused(self):
        self.path.unlink()
        config = configuration(evidence_fence={"path": str(self.path)})
        with self.assertRaises(sqlite3.Error):
            build_managed_gateway(config, self.state, LocalIdentity("app-test", "operator-test"))
        self.assertFalse(self.path.exists()); self.assertFalse(self.state.exists())
        with self.assertRaisesRegex(ValueError, "only one SQLite"):
            build_managed_gateway(config, self.state, LocalIdentity("app-test", "operator-test"),
                                  shared_dsn="postgresql://unused.invalid/test")


if __name__ == "__main__":
    unittest.main()
