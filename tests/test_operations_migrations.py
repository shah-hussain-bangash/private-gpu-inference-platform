from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from platform_local.operations_migrations import create_operations_tables
from platform_local.operations_store import OperationsStore
from platform_local.release_store import ReleaseStore


class OperationsMigrationTests(TestCase):
    def test_legacy_observations_survive_upgrade_and_reopen(self):
        with TemporaryDirectory() as directory:
            store = ReleaseStore(Path(directory) / "legacy.sqlite3", "stable", {"stable": "fixture"})
            with store.write() as db:
                create_operations_tables(db, store.operation_columns)
                db.execute("""
                    INSERT INTO inference_observations
                        (captured, request_id, outcome, streaming, duration_ms)
                    VALUES (100, 'legacy-request', 'completed', 0, 1.5)
                """)
            for _ in range(2):
                OperationsStore(store)
            with closing(store.connect()) as db:
                versions = [row["version"] for row in db.execute(
                    "SELECT version FROM operations_schema_migrations ORDER BY version"
                )]
                row = db.execute("SELECT * FROM inference_observations").fetchone()
                self.assertEqual(versions, [1, 2, 3, 4])
                self.assertEqual((row["request_id"], row["duration_ms"]), ("legacy-request", 1.5))
                self.assertIsNone(row["workload"])
                self.assertIsNone(row["canary_generation"])

    def test_unknown_schema_version_blocks_startup(self):
        with TemporaryDirectory() as directory:
            store = ReleaseStore(Path(directory) / "state.sqlite3", "stable", {"stable": "fixture"})
            OperationsStore(store)
            with store.write() as db:
                db.execute("INSERT INTO operations_schema_migrations VALUES (99)")
            with self.assertRaisesRegex(ValueError, "schema history is incompatible"):
                OperationsStore(store)
