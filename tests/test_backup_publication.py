"""Owned SQLite backup publication: native file flushes and controlled failure paths."""
from contextlib import closing, redirect_stderr
from hashlib import file_digest
import io
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
from time import time
import unittest
from unittest.mock import patch

from platform_local.canary import CanaryPolicy
from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.release_store import ReleaseStore
from rehearsal import state_backup as backup
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration


class BackupPublicationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "source.sqlite"
        self.destination = self.folder / "snapshot.sqlite"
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

    def read_snapshot(self):
        with closing(sqlite3.connect(self.destination.as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            state = ReleaseStore.read(db)
            events = [{**dict(row), "detail": json.loads(row["detail"])}
                      for row in db.execute("SELECT * FROM release_events ORDER BY generation")]
        return state, events

    def test_native_snapshot_preserves_pending_approval_canary_and_audit(self):
        before, history = self.store.status(), self.store.history(0, 100)
        receipt = backup.backup_state(self.source, self.destination)
        self.assertEqual(self.read_snapshot(), (before, history))
        self.assertEqual(self.store.status(), before)
        with self.destination.open("rb") as stream:
            self.assertEqual(file_digest(stream, "sha256").hexdigest(), receipt["sha256"])
        self.assertTrue(receipt["integrity_ok"])
        self.assertEqual(receipt["publication"]["file_sync"], "completed")
        self.assertFalse(receipt["publication"]["power_loss_tested"])
        if os.name == "nt":
            self.assertEqual(receipt["publication"]["directory_sync"], "not-supported-by-this-implementation")
            self.assertIsNone(receipt["permissions"]["posix_mode"])
            self.assertFalse(receipt["permissions"]["windows_acl_verified"])
        else:
            self.assertEqual(receipt["publication"]["directory_sync"], "completed")
            self.assertEqual(receipt["permissions"]["posix_mode"], "0600")

    def test_file_flush_uses_a_writable_descriptor_without_changing_contents(self):
        real_fsync = os.fsync
        regular_files = []
        def checked_flush(descriptor):
            if stat.S_ISREG(os.fstat(descriptor).st_mode):
                self.assertEqual(os.write(descriptor, b""), 0)
                regular_files.append(descriptor)
            real_fsync(descriptor)
        with patch.object(backup.os, "fsync", side_effect=checked_flush):
            receipt = backup.backup_state(self.source, self.destination)
        self.assertEqual(len(regular_files), 1)
        self.assertEqual(self.read_snapshot()[0], self.store.status())
        self.assertEqual(receipt["publication"]["file_sync"], "completed")

    def test_failed_file_flush_does_not_publish_a_destination(self):
        before = self.store.status()
        with patch.object(backup.os, "fsync", side_effect=OSError("PRIVATE-flush")):
            with self.assertRaises(OSError):
                backup.backup_state(self.source, self.destination)
        self.assertFalse(self.destination.exists())
        self.assertEqual(self.store.status(), before)

    def test_failed_snapshot_validation_does_not_publish(self):
        with patch.object(backup, "snapshot_restore", return_value={
                "integrity_ok": False, "foreign_keys_ok": True, "release_state_preserved": True}):
            with self.assertRaises(ValueError):
                backup.backup_state(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_existing_destination_is_never_overwritten(self):
        self.destination.write_bytes(b"existing-owned-fixture")
        with self.assertRaises(FileExistsError):
            backup.backup_state(self.source, self.destination)
        self.assertEqual(self.destination.read_bytes(), b"existing-owned-fixture")

    def test_destination_created_during_publication_is_preserved(self):
        real_link = os.link
        def racing_link(source, destination):
            with self.destination.open("xb") as stream:
                stream.write(b"competing-owned-fixture")
            real_link(source, destination)
        with patch.object(backup.os, "link", side_effect=racing_link):
            with self.assertRaises(FileExistsError):
                backup.backup_state(self.source, self.destination)
        self.assertEqual(self.destination.read_bytes(), b"competing-owned-fixture")

    def test_directory_flush_failure_retains_valid_published_snapshot_without_success(self):
        with patch.object(backup, "sync_parent", side_effect=OSError("PRIVATE-directory")):
            with self.assertRaises(backup.BackupPublicationUnconfirmed):
                backup.backup_state(self.source, self.destination)
        self.assertTrue(self.destination.exists())
        self.assertEqual(self.read_snapshot()[0], self.store.status())
        with self.assertRaises(FileExistsError):
            backup.backup_state(self.source, self.destination)

    def test_cli_distinguishes_unconfirmed_publication_without_private_details(self):
        errors = io.StringIO()
        with patch("sys.argv", ["backup", "--source", "PRIVATE-source", "--destination", "PRIVATE-target"]), \
                patch.object(backup, "backup_state", side_effect=backup.BackupPublicationUnconfirmed("PRIVATE-cause")), \
                redirect_stderr(errors):
            with self.assertRaises(SystemExit) as raised:
                backup.main()
        self.assertEqual(raised.exception.code, 3)
        self.assertIn("was published", errors.getvalue())
        self.assertNotIn("PRIVATE", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
