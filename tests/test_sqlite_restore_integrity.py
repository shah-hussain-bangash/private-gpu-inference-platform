"""Logical SQLite restore integrity; mutations affect only disposable restored copies."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout, closing
import io
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal import sqlite_restore_integrity as integrity
from rehearsal import staging_checks as staging
from rehearsal import state_backup
import test_restore_copy_budget as budget_fixtures


CRITICAL_CHANGES = [
    ("approval-cleared", "UPDATE release_state SET approval=NULL WHERE id=1"),
    ("canary-removed", "DELETE FROM release_canary"),
    ("audit-value-changed", "UPDATE release_events SET actor='PRIVATE-synthetic-altered' WHERE generation=1"),
    ("revision-fingerprint-changed", "UPDATE revisions SET fingerprint='PRIVATE-synthetic-altered' WHERE name='candidate'"),
]


@contextmanager
def changed_replica(statement):
    real_connect = sqlite3.connect
    class ChangedCopy(sqlite3.Connection):
        def backup(self, target, *args, **kwargs):
            super().backup(target, *args, **kwargs)
            if Path(target.execute("PRAGMA database_list").fetchone()[2]).name == "restored.sqlite":
                target.execute(statement)
                target.commit()
    with patch.object(staging.sqlite3, "connect",
                      side_effect=lambda *args, **kwargs: real_connect(*args, **kwargs, factory=ChangedCopy)):
        yield


class SQLiteRestoreIntegrityTests(unittest.TestCase):
    def setUp(self):
        fixture = budget_fixtures.RestoreCopyBudgetTests(
            "test_real_exclusive_lock_times_out_cleans_owned_restore_and_allows_explicit_retry")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.source, self.folder, self.store = fixture.source, fixture.folder, fixture.store

    def extra_rows(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript('''
                CREATE TABLE "owned ""quoted" ("v""field", payload BLOB);
                CREATE TABLE owned_numeric(value);
                INSERT INTO owned_numeric VALUES (1);
                CREATE TABLE owned_case(value TEXT COLLATE NOCASE);
                INSERT INTO owned_case VALUES ('a'), ('A');
                CREATE TABLE owned_sequence(id INTEGER PRIMARY KEY AUTOINCREMENT, note TEXT);
                INSERT INTO owned_sequence(id,note) VALUES (42,'synthetic deleted high-water mark');
                DELETE FROM owned_sequence WHERE id=42;
            ''')
            db.executemany('INSERT INTO "owned ""quoted" VALUES (?, ?)',
                           [(None, b"\x00\xff"), ("synthetic", b"duplicate"), ("synthetic", b"duplicate"),
                            ("Arabic synthetic: مرحبا", b"\x01")])
            db.commit()

    def test_all_four_parent_false_acceptances_are_blocked_without_source_changes(self):
        before = self.store.status(), self.store.history(0, 100)
        for label, statement in CRITICAL_CHANGES:
            with self.subTest(label=label), changed_replica(statement):
                report = staging.snapshot_restore(self.source)
            self.assertTrue(report["integrity_ok"])
            self.assertTrue(report["foreign_keys_ok"])
            self.assertTrue(report["schema_preserved"])
            self.assertFalse(report["logical_content_preserved"])
            self.assertFalse(report["release_state_preserved"])
            self.assertNotIn("PRIVATE", json.dumps(report))
            self.assertEqual((self.store.status(), self.store.history(0, 100)), before)

    def test_valid_quoted_columns_blobs_null_duplicates_types_and_sequence_are_preserved(self):
        self.extra_rows()
        before = self.source.read_bytes()
        report = staging.snapshot_restore(self.source)
        for field in ("integrity_ok", "foreign_keys_ok", "release_state_preserved",
                      "schema_preserved", "logical_content_preserved", "sequences_preserved"):
            self.assertIs(report[field], True)
        self.assertGreater(report["tables_checked"], 6)
        self.assertEqual(report["comparison_scope"], "declared-schema-typed-visible-rows-and-autoincrement")
        self.assertEqual(report["comparison_max_tables"], 128)
        self.assertEqual(report["comparison_max_rows"], 100_000)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertNotIn("مرحبا", json.dumps(report, ensure_ascii=False))
        self.assertNotIn("synthetic", json.dumps(report))

    def test_equal_counts_do_not_hide_values_duplicates_storage_types_or_sequence_changes(self):
        self.extra_rows()
        changes = [
            ('UPDATE "owned ""quoted" SET payload=X\'02\' WHERE rowid=2', "logical_content_preserved"),
            ("UPDATE owned_numeric SET value=CAST(value AS REAL)", "logical_content_preserved"),
            ("UPDATE owned_case SET value='a' WHERE value='A' COLLATE BINARY", "logical_content_preserved"),
            ("UPDATE sqlite_sequence SET seq=seq+1 WHERE name='owned_sequence'", "sequences_preserved"),
            ("CREATE INDEX owned_extra_index ON owned_numeric(value)", "schema_preserved"),
        ]
        for statement, failed_field in changes:
            with self.subTest(field=failed_field, statement=statement), changed_replica(statement):
                report = staging.snapshot_restore(self.source)
            self.assertFalse(report[failed_field])
            self.assertFalse(report["release_state_preserved"])
            self.assertTrue(report["integrity_ok"])
            self.assertTrue(report["foreign_keys_ok"])
            if failed_field == "sequences_preserved":
                self.assertTrue(report["logical_content_preserved"])

    def test_content_after_the_first_row_batch_is_checked(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("CREATE TABLE owned_many(id INTEGER PRIMARY KEY, value TEXT)")
            db.executemany("INSERT INTO owned_many VALUES (?, ?)", [(n, "synthetic") for n in range(150)])
            db.commit()
        with changed_replica("UPDATE owned_many SET value='PRIVATE-later-row' WHERE id=149"):
            report = staging.snapshot_restore(self.source)
        self.assertFalse(report["logical_content_preserved"])
        self.assertFalse(report["release_state_preserved"])
        self.assertNotIn("PRIVATE", json.dumps(report))

    def test_comparison_limits_raise_instead_of_accepting_a_partial_scan(self):
        for setting in ("MAX_ROWS", "MAX_TABLES"):
            with self.subTest(setting=setting), patch.object(integrity, setting, 1):
                with self.assertRaises(ValueError):
                    staging.snapshot_restore(self.source)
                destination = self.folder / (setting + ".sqlite")
                with self.assertRaises(ValueError):
                    state_backup.backup_state(self.source, destination)
                self.assertFalse(destination.exists())
                self.assertEqual(list(self.folder.glob(".gateway-backup-*")), [])

    def test_backup_publisher_refuses_each_critical_corruption_before_publication(self):
        before = self.store.status(), self.store.history(0, 100)
        for label, statement in CRITICAL_CHANGES:
            destination = self.folder / (label + ".sqlite")
            with self.subTest(label=label), changed_replica(statement):
                with self.assertRaises(ValueError):
                    state_backup.backup_state(self.source, destination)
            self.assertFalse(destination.exists())
            self.assertEqual(list(self.folder.glob(".gateway-backup-*")), [])
        self.assertEqual((self.store.status(), self.store.history(0, 100)), before)

    def test_collector_cli_returns_failed_decision_even_when_all_identity_flags_pass(self):
        output, errors = io.StringIO(), io.StringIO()
        with changed_replica(CRITICAL_CHANGES[0][1]), \
                patch.object(staging, "check_identity", new_callable=AsyncMock, return_value={"synthetic": True}), \
                patch("sys.argv", ["staging", "--origin", "https://fixture.example", "--deployment", "fixture",
                                   "--revision", "a"*40, "--state-db", str(self.source), "--fixture"]), \
                redirect_stdout(output), redirect_stderr(errors):
            result = staging.main()
        self.assertEqual(result, 1)
        report = json.loads(output.getvalue())
        self.assertFalse(report["restore"]["release_state_preserved"])
        self.assertTrue(all(report["identity"].values()))
        self.assertEqual(report["environment"], "cpu-fixture")
        self.assertEqual(errors.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
