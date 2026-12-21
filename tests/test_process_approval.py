"""Fresh-process candidate isolation, including failed journal and primary writes."""
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx
from pydantic import ValidationError

from platform_local import release_evidence as binding
from platform_local.managed_gateway import PlatformConfig, build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.process_approval import ProcessApproval, ProcessApprovalError
from rehearsal.evaluate import DATASETS
import test_evidence_fence as base
from test_operations_platform import configuration, APP_HEADERS, OPS_HEADERS


def process_probe(root_text, action):
    root = Path(root_text); binding.ROOT = root / "sources"
    DATASETS["bilingual-holdout-v1"] = root / "legacy.json"
    config = PlatformConfig.model_validate(json.loads((root / "config.json").read_text()))
    backends = {name: base.CountedFixture() for name in ("stable", "candidate", "regressed")}
    app = build_managed_gateway(config, root / "state.sqlite", LocalIdentity("app-test", "operator-test"),
                                backend_factory=lambda spec: backends[spec.name])
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://fixture") as client:
            before = (await client.get("/internal/releases", headers=OPS_HEADERS)).json()
            reference = before["approval"] or {}
            current_binding = binding.EvaluationBinding(DATASETS["bilingual-holdout-v1"],
                binding.sha256((root / "legacy.json").read_bytes()).hexdigest()).pinned
            async def release(action):
                state = app.state.release_store.status()
                return await client.post("/internal/releases/" + action, json={"revision": "candidate"},
                    headers={**OPS_HEADERS, "X-Release-Generation": str(state["generation"])})
            extra = {}
            if action == "infer":
                with patch("platform_local.managed_gateway.canary_bucket", return_value=0):
                    response = await client.post("/v1/chat/completions", headers=APP_HEADERS, json={
                        "model": "local-test", "messages": [{"role": "user", "content": "synthetic probe"}], "max_tokens": 1})
            elif action == "revalidate":
                extra["old_promotion_status"] = (await release("promote")).status_code
                extra["validation_status"] = (await release("validate")).status_code
                extra["new_approval_owner_matches"] = (await client.get("/internal/releases", headers=OPS_HEADERS)).json()["approval_owner_matches"]
                response = await release("promote")
            else:
                response = await release("promote")
            final = app.state.release_store.status()
            print(json.dumps(dict(http_status=response.status_code, response_revision=response.headers.get("X-Model-Revision"),
                active=final["active"], generation=final["generation"], approval_present=final["approval"] is not None,
                canary_present=final["canary"] is not None, candidate_readiness_calls=backends["candidate"].ready_calls,
                candidate_generations=backends["candidate"].generations,
                policy_matches=reference.get("policy")==before["policy"],
                binding_matches=reference.get("quality_evidence",{}).get("binding")==current_binding,
                old_approval_owner_matches=before["approval_owner_matches"],
                routing_paused_before=before["candidate_routing_paused_by_owner"], **extra)))
    asyncio.run(run())


class ProcessOwnershipTests(unittest.TestCase):
    def test_owned_receipt_stamping_is_separate_from_quality(self):
        owner = ProcessApproval(True); detail = {"passed": False, "revision": "candidate"}
        receipt = owner.stamp(detail)
        self.assertNotIn("gateway_session", detail)
        self.assertFalse(receipt["passed"])
        self.assertTrue(owner.owns(receipt))
        owner.assert_approval(receipt)

    def test_new_instance_and_malformed_receipts_are_not_owned(self):
        first, second = ProcessApproval(True), ProcessApproval(True)
        receipt = first.stamp({"passed": True})
        self.assertFalse(second.owns(receipt))
        for value in (None, {}, {"gateway_session": 1}, {"gateway_session": "caller"}):
            with self.subTest(value=value), self.assertRaises(ProcessApprovalError):
                first.assert_approval(value)

    def test_persistent_compatibility_does_not_add_owner_restriction(self):
        owner = ProcessApproval(False)
        self.assertEqual(owner.stamp({"passed": True}), {"passed": True})
        self.assertTrue(owner.owns(None))
        owner.assert_approval(None)

    def test_inherited_creator_pid_is_not_silently_renewed(self):
        owner = ProcessApproval(True); receipt = owner.stamp({"passed": True})
        with patch("platform_local.process_approval.os.getpid", return_value=owner.creator_pid + 1):
            self.assertFalse(owner.owns(receipt))
            with self.assertRaises(ProcessApprovalError): owner.assert_approval(receipt)
            with self.assertRaises(ProcessApprovalError): owner.stamp({"passed": True})

    @unittest.skipUnless(hasattr(os, "fork"), "Requires an owned POSIX fork.")
    def test_actual_owned_fork_does_not_inherit_eligibility(self):
        code = """import json,os
from platform_local.process_approval import ProcessApproval
owner=ProcessApproval(True);receipt=owner.stamp({'passed':True});r,w=os.pipe()
pid=os.fork()
if pid==0:
    os.close(r);os.write(w,b'1' if owner.owns(receipt) else b'0');os.close(w);os._exit(0)
os.close(w);child=os.read(r,1);os.close(r);_,status=os.waitpid(pid,0)
print(json.dumps({'parent_owner':owner.owns(receipt),'child_owner':child==b'1','child_exit':os.waitstatus_to_exitcode(status)}))
"""
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.fork_result = json.loads(result.stdout)
        self.assertEqual(self.fork_result, {"parent_owner": True, "child_owner": False, "child_exit": 0})

    def test_invalid_scope_and_shared_configuration_refused_before_state_open(self):
        with self.assertRaises(ValidationError): configuration(approval_scope="caller-selected")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "state.sqlite"
            with self.assertRaisesRegex(ValueError, "not shared state"):
                build_managed_gateway(configuration(approval_scope="gateway-process"), path,
                    LocalIdentity("app-test", "operator-test"), shared_dsn="postgresql://unused.invalid/test")
            self.assertFalse(path.exists())


class ProcessGatewayTests(unittest.IsolatedAsyncioTestCase):
    # Reuse the established private dataset/SQLite fixture without inheriting its test cases.
    asyncSetUp = base.FenceGatewayTests.asyncSetUp
    build = base.FenceGatewayTests.build
    release = base.FenceGatewayTests.release
    approve = base.FenceGatewayTests.approve
    fault = base.FenceGatewayTests.fault
    infer = base.FenceGatewayTests.infer

    async def child(self, action):
        command = [sys.executable, "-c", "import sys;sys.path.insert(0,'tests');from test_process_approval import process_probe;process_probe(sys.argv[1],sys.argv[2])",
                   str(self.root), action]
        result = await asyncio.to_thread(subprocess.run, command, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.probe_result = json.loads(result.stdout)
        self.assertTrue(self.probe_result["policy_matches"], self.probe_result)
        self.assertTrue(self.probe_result["binding_matches"], self.probe_result)
        self.assertFalse(self.probe_result["old_approval_owner_matches"], self.probe_result)
        return self.probe_result

    async def test_current_instance_can_validate_and_promote(self):
        self.build(fenced=False, approval_scope="gateway-process"); await self.approve()
        status = (await self.client.get("/internal/releases", headers=OPS_HEADERS)).json()
        self.assertTrue(status["approval_owner_matches"])
        self.assertEqual(status["approval_scope"], "gateway-process")
        (await self.release("promote")).raise_for_status()
        self.assertEqual(self.store.status()["active"], "candidate")

    async def test_healthy_reconstruction_requires_new_approval(self):
        self.build(fenced=False, approval_scope="gateway-process"); await self.approve()
        result = await self.child("promote")
        self.assertEqual(result["http_status"], 409)
        self.assertEqual(result["active"], "stable")
        self.assertFalse(result["approval_present"])
        self.assertEqual(result["candidate_readiness_calls"], 0)
        self.assertEqual(result["candidate_generations"], 0)

    async def test_dual_write_failure_keeps_persisted_canary_paused_in_new_process(self):
        self.build(approval_scope="gateway-process", canary={"max_percent":25,"minimum_samples":5})
        await self.approve(); (await self.release("canary", percent=5)).raise_for_status(); self.fault(journal=True)
        self.dataset.write_bytes(self.original + b"\n")
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "stable")
        self.assertEqual(self.fence.ceiling(), -1)
        self.dataset.write_bytes(self.original)
        result = await self.child("infer")
        self.assertEqual(result["http_status"], 200)
        self.assertEqual(result["response_revision"], "stable")
        self.assertTrue(result["canary_present"])
        self.assertTrue(result["approval_present"])
        self.assertTrue(result["routing_paused_before"])
        self.assertEqual(result["generation"], 2)
        self.assertEqual(result["candidate_generations"], 0)

    async def test_dual_write_failure_blocks_reconstructed_promotion_before_readiness(self):
        self.build(approval_scope="gateway-process"); await self.approve(); self.fault(journal=True)
        self.dataset.write_bytes(self.original + b"\n"); await self.release("promote")
        self.dataset.write_bytes(self.original)
        result = await self.child("promote")
        self.assertEqual(result["http_status"], 503)
        self.assertTrue(result["approval_present"])
        self.assertEqual(result["candidate_readiness_calls"], 0)
        self.assertEqual(result["candidate_generations"], 0)

    async def test_after_fault_repair_new_process_revalidation_restores_eligibility(self):
        self.build(approval_scope="gateway-process"); await self.approve(); self.fault(journal=True)
        self.dataset.write_bytes(self.original + b"\n"); await self.release("promote")
        self.dataset.write_bytes(self.original)
        with self.store.write() as db: db.execute("DROP TRIGGER audit_fault")
        with closing(sqlite3.connect(self.path)) as db, db: db.execute("DROP TRIGGER fence_fault")
        result = await self.child("revalidate")
        self.assertEqual(result["old_promotion_status"], 409)
        self.assertEqual(result["validation_status"], 200)
        self.assertTrue(result["new_approval_owner_matches"])
        self.assertEqual(result["http_status"], 200)
        self.assertEqual(result["active"], "candidate")
        self.assertEqual(result["generation"], 4)

    async def test_caller_cannot_override_process_receipt_or_scope(self):
        self.build(fenced=False, approval_scope="gateway-process"); await self.approve()
        before = self.store.status()
        for extra in ({"gateway_session":"caller"},{"approval_scope":"persistent-evidence"}):
            response = await self.release("promote", **extra)
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.store.status(), before)

    async def test_inherited_process_validation_refuses_before_state_change(self):
        self.build(fenced=False, approval_scope="gateway-process")
        before = self.store.status()
        with patch.object(ProcessApproval, "assert_process", side_effect=ProcessApprovalError("gateway_process_rebuild_required")):
            response = await self.release("validate")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.store.status(), before)
        self.assertEqual(self.backends["candidate"].ready_calls, 0)
        self.assertEqual(self.backends["candidate"].generations, 0)

    async def test_frozen_refusal_does_not_fall_back_to_fixture_inference(self):
        self.build(fenced=False, approval_scope="gateway-process", release_quality_mode="frozen-workstation-v1")
        response = await self.release("validate")
        self.assertEqual(response.status_code, 422)
        self.assertIsNone(self.store.status()["approval"])
        self.assertEqual(self.backends["candidate"].ready_calls, 0)
        self.assertEqual(self.backends["candidate"].generations, 0)


if __name__ == "__main__":
    unittest.main()
