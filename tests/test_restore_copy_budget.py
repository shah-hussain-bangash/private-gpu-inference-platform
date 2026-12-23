"""Restore-copy contention, shared deadline and sanitized collector failure controls."""
from argparse import Namespace
from contextlib import closing, redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from time import time
import unittest
from unittest.mock import AsyncMock, patch

from platform_local.canary import CanaryPolicy
from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from rehearsal import staging_checks as staging
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration


class RestoreCopyBudgetTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "source.sqlite"
        app = build_managed_gateway(configuration(), self.source, LocalIdentity("app-test", "ops-test"),
                                    backend_factory=lambda spec: FixtureRevision(spec.name))
        self.store = app.state.release_store
        self.store.record_validation(0, actor="synthetic-validator", detail={
            "passed": True, "revision": "candidate", "policy": "fixture-policy",
            "fingerprint": self.store.revisions["candidate"], "checked_at": int(time())})
        self.store.set_canary(1, actor="synthetic-promoter", revision="candidate", percent=5,
                              policy="fixture-policy", ttl=600,
                              limits=CanaryPolicy(max_percent=25, minimum_samples=5))
        self.store.begin_evidence_check(2)

    def test_real_exclusive_lock_times_out_cleans_owned_restore_and_allows_explicit_retry(self):
        code = """
import json, sys, tempfile
from pathlib import Path
from time import monotonic
from rehearsal.staging_checks import snapshot_restore
source, folder = map(Path, sys.argv[1:])
tempfile.tempdir = str(folder)
started = monotonic()
try:
    snapshot_restore(source, copy_timeout=0.15)
except TimeoutError:
    print(json.dumps({"outcome": "timeout", "seconds": monotonic()-started,
                      "remaining_candidates": len(list(folder.glob("gateway-restore-*")))}))
else:
    raise SystemExit("Locked restore unexpectedly succeeded")
"""
        before = self.store.status(), self.store.history(0, 100)
        with closing(sqlite3.connect(self.source)) as writer:
            writer.execute("PRAGMA journal_mode=DELETE")
            writer.execute("BEGIN EXCLUSIVE")
            result = subprocess.run([sys.executable, "-c", code, str(self.source), str(self.folder)],
                                    cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
                                    check=True, timeout=5)
            observation = json.loads(result.stdout)
            self.assertEqual(observation["outcome"], "timeout")
            self.assertEqual(observation["remaining_candidates"], 0)
            writer.rollback()
        self.assertEqual((self.store.status(), self.store.history(0, 100)), before)
        with patch.object(staging.tempfile, "tempdir", str(self.folder)):
            receipt = staging.snapshot_restore(self.source, copy_timeout=2)
        self.assertTrue(receipt["integrity_ok"])
        self.assertTrue(receipt["foreign_keys_ok"])
        self.assertTrue(receipt["release_state_preserved"])
        self.assertEqual(receipt["generation"], before[0]["generation"])
        self.assertEqual(receipt["table_counts"]["release_events"], len(before[1]))
        self.assertEqual(receipt["restore_copy"]["timeout_seconds"], 2)
        self.assertEqual(receipt["restore_copy"]["copy_stages"], 2)
        self.assertFalse(receipt["restore_copy"]["hard_wall_clock_bound"])
        self.assertEqual(list(self.folder.glob("gateway-restore-*")), [])
        self.assertEqual((self.store.status(), self.store.history(0, 100)), before)

    def test_one_budget_covers_both_copies_and_rejects_late_done(self):
        for ticks in ([0, 0, 31], [0, 0, .4, .5, .6, 1.1]):
            with self.subTest(ticks=ticks), patch.object(staging.tempfile, "tempdir", str(self.folder)), \
                    patch.object(staging, "monotonic", side_effect=ticks) as clock:
                with self.assertRaises(TimeoutError):
                    staging.snapshot_restore(self.source, copy_timeout=30 if len(ticks) == 3 else 1)
                self.assertEqual(clock.call_count, len(ticks))
                self.assertEqual(list(self.folder.glob("gateway-restore-*")), [])

    def test_active_multi_page_copy_cannot_reset_the_deadline(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("CREATE TABLE owned_large_fixture (data BLOB)")
            db.executemany("INSERT INTO owned_large_fixture VALUES (zeroblob(4096))", [()] * 600)
            db.commit()
            self.assertGreater(db.execute("PRAGMA page_count").fetchone()[0], 512)
        before = self.source.read_bytes()
        with patch.object(staging.tempfile, "tempdir", str(self.folder)), \
                patch.object(staging, "monotonic", side_effect=[0, 0, 1, 31]):
            with self.assertRaises(TimeoutError):
                staging.snapshot_restore(self.source)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(list(self.folder.glob("gateway-restore-*")), [])

    def test_invalid_budgets_fail_before_source_and_temporary_io(self):
        for value in (0, -1, float("nan"), float("inf"), float("-inf"), 301, True, None, "invalid"):
            with self.subTest(value=value), patch.object(staging.sqlite3, "connect") as connect, \
                    patch.object(staging.tempfile, "TemporaryDirectory") as temporary, \
                    patch.object(staging.Path, "resolve") as resolve:
                with self.assertRaises(ValueError):
                    staging.snapshot_restore(self.source, copy_timeout=value)
                connect.assert_not_called()
                temporary.assert_not_called()
                resolve.assert_not_called()

    def test_invalid_cli_budget_never_starts_identity_or_restore(self):
        for value in ("0", "-1", "nan", "inf", "301", "invalid"):
            errors = io.StringIO()
            with self.subTest(value=value), patch("sys.argv", [
                    "staging", "--origin", "https://fixture.example", "--deployment", "fixture",
                    "--revision", "a"*40, "--state-db", "PRIVATE-source", "--restore-copy-timeout-seconds", value]), \
                    patch.object(staging, "execute", new_callable=AsyncMock) as execute, redirect_stderr(errors):
                with self.assertRaises(SystemExit) as raised:
                    staging.main()
                self.assertEqual(raised.exception.code, 2)
                execute.assert_not_called()
                self.assertNotIn("PRIVATE", errors.getvalue())

    def test_cli_timeout_has_no_success_report_or_private_details(self):
        errors, output = io.StringIO(), io.StringIO()
        with patch("sys.argv", ["staging", "--origin", "https://fixture.example", "--deployment", "fixture",
                               "--revision", "a"*40, "--state-db", "PRIVATE-source"]), \
                patch.object(staging, "execute", new_callable=AsyncMock,
                             side_effect=TimeoutError("PRIVATE-cause")), redirect_stderr(errors), redirect_stdout(output):
            with self.assertRaises(SystemExit) as raised:
                staging.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("TimeoutError", errors.getvalue())
        self.assertNotIn("PRIVATE", errors.getvalue())
        self.assertEqual(output.getvalue(), "")


class RestoreCollectorBudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_programmatic_budget_prevents_network_access(self):
        with patch.object(staging.httpx, "AsyncClient") as client:
            with self.assertRaises(ValueError):
                await staging.execute(Namespace(restore_copy_timeout=float("nan")))
            client.assert_not_called()

    async def test_configured_budget_reaches_restore_and_timeout_prevents_report(self):
        args = Namespace(revision="a"*40, deployment="fixture", origin="https://fixture.example",
                         fixture=True, state_db=Path("PRIVATE-source"), restore_copy_timeout=.25)
        with patch.object(staging, "check_identity", new_callable=AsyncMock, return_value={"fixture": True}), \
                patch.object(staging, "snapshot_restore", side_effect=TimeoutError("controlled timeout")) as restore:
            with self.assertRaises(TimeoutError):
                await staging.execute(args)
        restore.assert_called_once_with(args.state_db, copy_timeout=.25)


if __name__ == "__main__":
    unittest.main()
