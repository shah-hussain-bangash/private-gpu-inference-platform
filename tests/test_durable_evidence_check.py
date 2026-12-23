"""Durable evidence-check holds using disposable state and synthetic legacy inference."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import tempfile
from pathlib import Path
from time import time
import unittest
from unittest.mock import patch

from platform_local.canary import CanaryPolicy
from platform_local.release_store import ReleaseConflict, ReleaseStore
from platform_local import release_evidence as binding
import test_evidence_fence as fixtures


class DurableCheckGatewayTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.FenceGatewayTests.asyncSetUp
    build = fixtures.FenceGatewayTests.build
    release = fixtures.FenceGatewayTests.release
    approve = fixtures.FenceGatewayTests.approve
    fault = fixtures.FenceGatewayTests.fault
    child = fixtures.FenceGatewayTests.child
    infer = fixtures.FenceGatewayTests.infer

    async def test_default_canary_hold_survives_fresh_process_and_restored_evidence(self):
        self.build(fenced=False, canary={"max_percent":25,"minimum_samples":5})
        await self.approve()
        (await self.release("canary", percent=5)).raise_for_status()
        self.fault()
        self.dataset.write_bytes(self.original + b"\n")
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "stable")
        self.dataset.write_bytes(self.original)
        result = await self.child("infer")
        self.assertEqual(result["response_revision"], "stable")
        self.assertEqual(result["candidate_generations"], 0)

    async def test_default_promotion_hold_survives_fresh_process_and_restored_evidence(self):
        self.build(fenced=False)
        await self.approve()
        self.fault()
        self.dataset.write_bytes(self.original + b"\n")
        self.assertEqual((await self.release("promote")).status_code, 503)
        self.dataset.write_bytes(self.original)
        result = await self.child("promote")
        self.assertEqual(result["http_status"], 409)
        self.assertEqual(result["active"], "stable")
        self.assertEqual(result["candidate_readiness_calls"], 0)

    async def test_dual_revocation_write_failure_cannot_resume_in_fresh_process(self):
        self.build(canary={"max_percent":25,"minimum_samples":5})
        await self.approve()
        (await self.release("canary", percent=5)).raise_for_status()
        self.fault(journal=True)
        self.dataset.write_bytes(self.original + b"\n")
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "stable")
        self.assertEqual(self.fence.ceiling(), -1)
        self.dataset.write_bytes(self.original)
        result = await self.child("infer")
        self.assertEqual(result["response_revision"], "stable")
        self.assertEqual(result["candidate_generations"], 0)

    async def test_pending_peer_check_pauses_candidate_without_clearing_peer_marker(self):
        self.build(fenced=False, canary={"max_percent":25,"minimum_samples":5})
        await self.approve()
        (await self.release("canary", percent=5)).raise_for_status()
        before = self.store.status()
        ticket = self.store.begin_evidence_check(before["generation"])
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "stable")
        self.assertEqual(self.store.status()["approval"]["evidence_check_pending"], ticket)
        status = (await self.client.get("/internal/releases", headers=fixtures.OPS_HEADERS)).json()
        self.assertTrue(status["candidate_evidence_check_pending"])
        self.assertTrue(status["candidate_routing_paused_by_evidence_check"])
        self.store.finish_evidence_check(before["generation"], ticket)
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "candidate")

    async def test_failed_intent_write_prevents_evidence_replay_and_candidate_calls(self):
        self.build(fenced=False, canary={"max_percent":25,"minimum_samples":5})
        await self.approve()
        (await self.release("canary", percent=5)).raise_for_status()
        before = self.backends["candidate"].generations
        with patch.object(self.store, "begin_evidence_check", side_effect=sqlite3.OperationalError("PRIVATE")), \
                patch.object(binding.EvaluationBinding, "report") as replay:
            response = await self.infer()
        self.assertEqual(response.headers["X-Model-Revision"], "stable")
        replay.assert_not_called()
        self.assertEqual(self.backends["candidate"].generations, before)


    async def test_cancelled_replay_leaves_intent_for_fresh_process(self):
        import threading
        entered, proceed, finished = threading.Event(), threading.Event(), threading.Event()
        self.build(fenced=False, canary={"max_percent":25,"minimum_samples":5})
        await self.approve()
        (await self.release("canary", percent=5)).raise_for_status()
        original_report = binding.EvaluationBinding.report

        def waiting(instance, *args, **kwargs):
            entered.set()
            try:
                if not proceed.wait(3):
                    raise RuntimeError("controlled replay wait expired")
                return original_report(instance, *args, **kwargs)
            finally:
                finished.set()

        with patch.object(binding.EvaluationBinding, "report", waiting):
            task = asyncio.create_task(self.infer())
            try:
                self.assertTrue(await asyncio.to_thread(entered.wait, 2))
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            finally:
                proceed.set()
                await asyncio.gather(task, return_exceptions=True)
                self.assertTrue(await asyncio.to_thread(finished.wait, 2))
        self.assertIn("evidence_check_pending", self.store.status()["approval"])
        result = await self.child("infer")
        self.assertEqual(result["response_revision"], "stable")
        self.assertEqual(result["candidate_generations"], 0)

    async def test_failed_completion_receipt_holds_candidate_after_restart(self):
        self.build(fenced=False, canary={"max_percent":25,"minimum_samples":5})
        await self.approve()
        (await self.release("canary", percent=5)).raise_for_status()
        with patch.object(self.store, "finish_evidence_check", side_effect=sqlite3.OperationalError("PRIVATE")):
            response = await self.infer()
        self.assertEqual(response.headers["X-Model-Revision"], "stable")
        self.assertIn("evidence_check_pending", self.store.status()["approval"])
        result = await self.child("infer")
        self.assertEqual(result["response_revision"], "stable")
        self.assertEqual(result["candidate_generations"], 0)


    async def test_promotion_keeps_intent_until_transition_transaction(self):
        self.build(fenced=False)
        await self.approve()
        original_switch = self.store.switch
        receipts = []

        def checked_switch(*args, **kwargs):
            ticket = kwargs["evidence_ticket"]
            self.assertEqual(self.store.status()["approval"]["evidence_check_pending"], ticket)
            receipts.append(ticket)
            return original_switch(*args, **kwargs)

        with patch.object(self.store, "switch", side_effect=checked_switch):
            response = await self.release("promote")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(receipts), 1)
        self.assertEqual(self.store.status()["active"], "candidate")
        self.assertIsNone(self.store.status()["approval"])


    async def test_expected_gate_rejection_does_not_strand_valid_canary(self):
        self.build(fenced=False, canary={"max_percent":25,"minimum_samples":100})
        await self.approve()
        (await self.release("canary", percent=5)).raise_for_status()
        response = await self.release("canary", percent=10)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["category"], "canary_gate_pending_or_failed")
        self.assertNotIn("evidence_check_pending", self.store.status()["approval"])
        self.assertEqual(self.store.status()["canary"]["percent"], 5)
        self.assertEqual((await self.infer()).headers["X-Model-Revision"], "candidate")


class DurableCheckStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "state.sqlite"
        self.revisions = {"stable":"synthetic-stable","candidate":"synthetic-candidate"}
        self.store = ReleaseStore(self.path, "stable", self.revisions)
        self.detail = dict(passed=True, revision="candidate", policy="fixture-policy",
                           fingerprint=self.revisions["candidate"], checked_at=int(time()))
        self.store.record_validation(0, actor="fixture-validator", detail=self.detail)

    def test_intent_persists_and_only_matching_receipt_clears_it(self):
        history = self.store.history(0, 20)
        ticket = self.store.begin_evidence_check(1)
        reopened = ReleaseStore(self.path, "stable", self.revisions)
        self.assertEqual(reopened.status()["approval"]["evidence_check_pending"], ticket)
        self.assertIsNone(reopened.begin_evidence_check(1))
        with self.assertRaises(ReleaseConflict):
            reopened.finish_evidence_check(1, "not-the-owner")
        self.assertEqual(reopened.status()["approval"]["evidence_check_pending"], ticket)
        reopened.finish_evidence_check(1, ticket)
        self.assertEqual(reopened.status()["approval"], self.detail)
        self.assertEqual(reopened.history(0, 20), history)

    def test_pending_check_blocks_direct_promotion_and_canary(self):
        self.store.begin_evidence_check(1)
        for action in ("promote", "canary"):
            with self.subTest(action=action), self.assertRaises(ReleaseConflict):
                if action == "promote":
                    self.store.switch(1, action="promote", actor="fixture", revision="candidate",
                                      policy="fixture-policy", ttl=600)
                else:
                    self.store.set_canary(1, actor="fixture", revision="candidate", percent=5,
                                          policy="fixture-policy", ttl=600,
                                          limits=CanaryPolicy(max_percent=25, minimum_samples=5))
        self.assertEqual(self.store.status()["generation"], 1)

    def test_superseded_check_cannot_clear_fresh_approval(self):
        ticket = self.store.begin_evidence_check(1)
        self.store.record_validation(1, actor="fixture-validator", detail=self.detail)
        before = self.store.status()
        with self.assertRaises(ReleaseConflict):
            self.store.finish_evidence_check(1, ticket)
        self.assertEqual(self.store.status(), before)

    def test_failed_revocation_keeps_previously_committed_intent(self):
        ticket = self.store.begin_evidence_check(1)
        with self.store.write() as db:
            db.execute("CREATE TRIGGER fault BEFORE INSERT ON release_events "
                       "WHEN NEW.action='evidence_invalidated' BEGIN SELECT RAISE(ABORT,'fixture'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.invalidate_evidence(1, actor="fixture-guard")
        reopened = ReleaseStore(self.path, "stable", self.revisions)
        self.assertEqual(reopened.status()["approval"]["evidence_check_pending"], ticket)
        self.assertEqual(reopened.status()["generation"], 1)

    def test_parallel_writers_cannot_replace_an_existing_intent(self):
        with ThreadPoolExecutor(max_workers=4) as executor:
            tickets = list(executor.map(lambda _: self.store.begin_evidence_check(1), range(4)))
        owned = [ticket for ticket in tickets if ticket is not None]
        self.assertEqual(len(owned), 1)
        self.assertEqual(self.store.status()["approval"]["evidence_check_pending"], owned[0])


    def test_failed_intent_transaction_preserves_original_approval(self):
        with self.store.write() as db:
            db.execute("CREATE TRIGGER fault BEFORE UPDATE ON release_state "
                       "WHEN NEW.approval LIKE '%evidence_check_pending%' "
                       "BEGIN SELECT RAISE(ABORT,'fixture'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.begin_evidence_check(1)
        reopened = ReleaseStore(self.path, "stable", self.revisions)
        self.assertEqual(reopened.status()["approval"], self.detail)
        self.assertEqual(reopened.status()["generation"], 1)

    def test_malformed_marker_stays_blocked_until_fresh_validation(self):
        import json
        with self.store.write() as db:
            db.execute("UPDATE release_state SET approval = ? WHERE id = 1",
                       (json.dumps({**self.detail, "evidence_check_pending": None}),))
        self.assertIsNone(self.store.begin_evidence_check(1))
        with self.assertRaises(ReleaseConflict):
            self.store.finish_evidence_check(1, None)
        self.assertIn("evidence_check_pending", self.store.status()["approval"])
        self.store.record_validation(1, actor="fixture-validator", detail=self.detail)
        self.assertNotIn("evidence_check_pending", self.store.status()["approval"])

    def test_known_rollback_is_available_with_pending_check(self):
        self.store.switch(1, action="promote", actor="fixture", revision="candidate",
                          policy="fixture-policy", ttl=600)
        self.store.record_validation(2, actor="fixture-validator", detail={
            **self.detail, "revision":"stable", "fingerprint":self.revisions["stable"]})
        self.store.begin_evidence_check(3)
        result = self.store.switch(3, action="rollback", actor="fixture", revision="stable",
                                   policy="fixture-policy", ttl=600)
        self.assertEqual(result["active"], "stable")
        self.assertIsNone(result["approval"])
        self.assertEqual(result["generation"], 4)


    def test_transition_audit_failure_keeps_intent_until_atomic_retry(self):
        ticket = self.store.begin_evidence_check(1)
        with self.store.write() as db:
            db.execute("CREATE TRIGGER fault BEFORE INSERT ON release_events "
                       "WHEN NEW.action='promote' BEGIN SELECT RAISE(ABORT,'fixture'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.switch(1, action="promote", actor="fixture", revision="candidate",
                              policy="fixture-policy", ttl=600, evidence_ticket=ticket)
        reopened = ReleaseStore(self.path, "stable", self.revisions)
        self.assertEqual(reopened.status()["approval"]["evidence_check_pending"], ticket)
        self.assertEqual(reopened.status()["active"], "stable")
        with self.store.write() as db:
            db.execute("DROP TRIGGER fault")
        result = self.store.switch(1, action="promote", actor="fixture", revision="candidate",
                                   policy="fixture-policy", ttl=600, evidence_ticket=ticket)
        self.assertEqual(result["active"], "candidate")
        self.assertEqual(result["generation"], 2)
        self.assertIsNone(result["approval"])
        self.assertEqual([r["action"] for r in self.store.history(0, 10)], ["validate", "promote"])

    def test_idempotent_canary_transition_consumes_only_its_own_intent(self):
        limits = CanaryPolicy(max_percent=25, minimum_samples=5)
        self.store.set_canary(1, actor="fixture", revision="candidate", percent=5,
                              policy="fixture-policy", ttl=600, limits=limits)
        ticket = self.store.begin_evidence_check(2)
        result = self.store.set_canary(2, actor="fixture", revision="candidate", percent=5,
                                       policy="fixture-policy", ttl=600, limits=limits, evidence_ticket=ticket)
        self.assertEqual(result["generation"], 2)
        self.assertNotIn("evidence_check_pending", self.store.status()["approval"])


if __name__ == "__main__":
    unittest.main()
