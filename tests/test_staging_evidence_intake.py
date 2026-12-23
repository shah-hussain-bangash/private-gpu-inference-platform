"""Advisory staging intake: assertions must be typed, complete and mutually consistent."""
from argparse import Namespace
from copy import deepcopy
from hashlib import sha256
import json
import unittest

from platform_local.production_evidence import CHECKS, TABLES
from rehearsal.production_review import IDENTITY_CHECKS, build, compile_review
from rehearsal import staging_checks
from rehearsal.staging_evidence import LOGICAL_FIELDS
from rehearsal.sqlite_restore_integrity import MAX_ROWS, MAX_TABLES
import test_restore_copy_budget as budget_fixtures


class StagingEvidenceIntakeTests(unittest.TestCase):
    def setUp(self):
        fixture = budget_fixtures.RestoreCopyBudgetTests(
            "test_real_exclusive_lock_times_out_cleans_owned_restore_and_allows_explicit_retry")
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.args = Namespace(revision="a"*40, deployment="synthetic-intake",
                              private_session=None, private_quality=None, managed_session=None, managed_quality=None,
                              recovery=None, staging=None, attestations=None)
        self.report = {
            "schema_version": 1, "git_revision": self.args.revision, "deployment": self.args.deployment,
            # Deliberate synthetic declaration; no actual approved environment is used.
            "environment": "operator-approved-staging", "identity": dict.fromkeys(IDENTITY_CHECKS, True),
            "restore": staging_checks.snapshot_restore(fixture.source),
        }

    def compile(self, report):
        return compile_review(self.args, staging=(report, "f"*64))

    def test_current_collector_restore_passes_only_reported_checks_without_mutation(self):
        original, source = deepcopy(self.report), self.fixture.source.read_bytes()
        result = self.compile(self.report)
        self.assertEqual(result.checks["State backup and restore"].status, "passed")
        self.assertEqual(result.checks["Staging identity"].status, "passed")
        self.assertTrue(all(result.checks[name].status == "pending"
                            for name in CHECKS if name not in ("Staging identity", "State backup and restore")))
        self.assertIn("Reported", result.checks["State backup and restore"].detail)
        self.assertEqual(self.report, original)
        self.assertEqual(self.fixture.source.read_bytes(), source)

    def test_each_failed_logical_check_overrides_true_legacy_flags(self):
        for field in ("schema_preserved", "logical_content_preserved", "sequences_preserved"):
            report = deepcopy(self.report)
            report["restore"][field] = False
            with self.subTest(field=field):
                result = self.compile(report)
                self.assertEqual(result.checks["State backup and restore"].status, "failed")
                self.assertEqual(result.checks["Staging identity"].status, "passed")
                self.assertTrue(report["restore"]["release_state_preserved"])

    def test_legacy_receipt_is_preserved_but_missing_logical_evidence_cannot_pass(self):
        report = deepcopy(self.report)
        for field in LOGICAL_FIELDS:
            report["restore"].pop(field)
        original = deepcopy(report)
        result = self.compile(report)
        check = result.checks["State backup and restore"]
        self.assertEqual(check.status, "failed")
        self.assertIn("Legacy", check.detail)
        self.assertEqual(check.sha256, "f"*64)
        self.assertEqual(report, original)

    def test_inconsistent_state_generation_and_counts_are_failed_evidence(self):
        changes = [
            lambda row: row.update(generation=None),
            lambda row: row["table_counts"].update(release_state=0),
            lambda row: row["table_counts"].update(revisions=0),
            lambda row: row.update(tables_checked=0),
            lambda row: row.update(tables_checked=MAX_TABLES+1),
            lambda row: row["table_counts"].update(benchmark_reports=MAX_ROWS+1),
        ]
        for index, change in enumerate(changes):
            report = deepcopy(self.report)
            change(report["restore"])
            with self.subTest(index=index):
                result = self.compile(report)
                self.assertEqual(result.checks["State backup and restore"].status, "failed")

    def test_malformed_shapes_versions_and_boolean_counters_are_invalid_input(self):
        changes = [
            lambda row: row.update(schema_version=True),
            lambda row: row.update(schema_version=2),
            lambda row: row.pop("schema_version"),
            lambda row: row.update(identity=[]),
            lambda row: row["identity"].pop(next(iter(IDENTITY_CHECKS))),
            lambda row: row["identity"].update(unknown_observation=False),
            lambda row: row["identity"].update(upstream_ready=1),
            lambda row: row.update(restore=[]),
            lambda row: row["restore"].pop("integrity_ok"),
            lambda row: row["restore"].update(integrity_ok="true"),
            lambda row: row["restore"].update(generation=True),
            lambda row: row["restore"].update(generation=1.0),
            lambda row: row["restore"].update(generation=-1),
            lambda row: row["restore"].pop("table_counts"),
            lambda row: row["restore"].update(table_counts=[]),
            lambda row: row["restore"]["table_counts"].pop(TABLES[0]),
            lambda row: row["restore"]["table_counts"].update(release_state=True),
            lambda row: row["restore"]["table_counts"].update(release_state=-1),
            lambda row: row["restore"].pop("tables_checked"),
            lambda row: row["restore"].update(logical_content_preserved=1),
        ]
        for index, change in enumerate(changes):
            report = deepcopy(self.report)
            change(report)
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.compile(report)
        with self.assertRaises(ValueError):
            self.compile([])

    def test_scope_and_comparison_limit_metadata_must_be_supported_and_typed(self):
        changes = [{"comparison_scope": "PRIVATE-unsupported"}]
        changes += [{"comparison_max_tables": value} for value in (True, 0, -1, MAX_TABLES+1, 128.0)]
        changes += [{"comparison_max_rows": value} for value in (True, 0, -1, MAX_ROWS+1, 100000.0)]
        changes += [{"tables_checked": value} for value in (True, -1, 7.0)]
        for change in changes:
            report = deepcopy(self.report)
            report["restore"].update(change)
            with self.subTest(change=change):
                with self.assertRaises(ValueError) as raised:
                    self.compile(report)
                self.assertNotIn("PRIVATE", str(raised.exception))

    def test_valid_failed_role_and_restore_observations_remain_failed_not_invalid(self):
        report = deepcopy(self.report)
        report["identity"]["upstream_ready"] = False
        report["restore"].update(release_state_preserved=False, generation=None)
        report["restore"]["table_counts"]["release_state"] = 0
        original = deepcopy(report)
        result = self.compile(report)
        self.assertEqual(result.checks["Staging identity"].status, "failed")
        self.assertEqual(result.checks["State backup and restore"].status, "failed")
        self.assertEqual(report, original)

    def test_file_build_reclassifies_changed_proof_and_binds_each_exact_input_digest(self):
        path = self.fixture.folder / "synthetic-staging-report.json"
        self.args.staging = path
        def save(report):
            raw = (json.dumps(report, sort_keys=True) + "\n").encode()
            path.write_bytes(raw)
            return sha256(raw).hexdigest()
        before = save(self.report)
        first = build(self.args).checks["State backup and restore"]
        self.assertEqual((first.status, first.sha256), ("passed", before))
        changed = deepcopy(self.report)
        changed["restore"]["logical_content_preserved"] = False
        after = save(changed)
        second = build(self.args).checks["State backup and restore"]
        self.assertEqual((second.status, second.sha256), ("failed", after))
        self.assertNotEqual(before, after)
        changed["git_revision"] = "b"*40
        save(changed)
        with self.assertRaises(ValueError):
            build(self.args)


if __name__ == "__main__":
    unittest.main()
