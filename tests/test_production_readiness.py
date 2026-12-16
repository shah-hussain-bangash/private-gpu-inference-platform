import json
from contextlib import closing
import sqlite3
import tempfile
import unittest
from argparse import Namespace
from copy import deepcopy
from pathlib import Path

import httpx

from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.production_evidence import CHECKS, ProductionReview
from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.operations_demo import FixtureRevision
from rehearsal.production_review import build
from rehearsal.staging_checks import check_identity, snapshot_restore
from test_operations_platform import configuration


class ProductionReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_staging_collectors_check_roles_and_restore_without_touching_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "source.sqlite"
            app = build_managed_gateway(
                configuration(), db, LocalIdentity("app-test", "operator-test"),
                backend_factory=lambda spec: FixtureRevision(spec.name),
            )
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test") as client:
                identity = await check_identity(client, "app-test", "operator-test")
            self.assertEqual(set(identity.values()), {True})
            result = snapshot_restore(db)
            self.assertTrue(result["integrity_ok"])
            self.assertTrue(result["release_state_preserved"])
            with closing(sqlite3.connect(db)) as live:
                self.assertEqual(live.execute("SELECT active FROM release_state").fetchone(), ("stable",))
            self.assertEqual(list(Path(tmp).glob("*backup*")), [])


    async def test_dashboard_records_staging_checks_without_overwriting_other_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = build_managed_gateway(
                configuration(), Path(tmp) / "staging.sqlite", LocalIdentity("app-test", "operator-test"),
                backend_factory=lambda spec: FixtureRevision(spec.name),
            )
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test") as client:
                auth = {"Authorization": "Bearer operator-test"}
                path = "/internal/operations/production-review"
                initial = (await client.get(path, headers=auth)).raise_for_status().json()
                self.assertEqual(len(initial["staging_checklist"]), 5)
                self.assertTrue(all(item["status"] == "pending" for item in initial["staging_checklist"]))
                page = (await client.get("/operations/")).raise_for_status().text
                self.assertIn("Staging evidence checklist", page)
                self.assertIn('id="evidence-dialog"', page)
                operation = {"git_revision": "a" * 40, "deployment": "gpu-staging", "name": "NAWA document trace",
                             "check": {"status": "passed", "detail": "Matched trace", "sha256": "b" * 64}}
                self.assertEqual((await client.patch(path, json=operation)).status_code, 401)
                self.assertEqual((await client.patch(path, headers=auth, json={
                    **operation, "check": {"status": "passed", "detail": "Missing digest"},
                })).status_code, 422)
                saved = (await client.patch(path, headers=auth, json=operation)).raise_for_status().json()
                self.assertEqual((await client.patch(path, headers=auth, json=operation)).status_code, 409)
                (await client.patch(path, headers=auth, json={
                    **operation, "base_review": saved["id"], "name": "Alert delivery",
                    "check": {"status": "attested", "detail": "On-call receipt staged-001"},
                })).raise_for_status()
                updated = (await client.get(path, headers=auth)).raise_for_status().json()
                integration = next(item for item in updated["staging_checklist"] if item["key"] == "integrations")
                self.assertEqual(integration["status"], "recorded")
                self.assertEqual([row["status"] for row in integration["checks"]], ["passed", "attested"])
                self.assertEqual(updated["latest"]["report"]["checks"]["NAWA document trace"]["sha256"], "b" * 64)


class EvidenceCompilerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.args = Namespace(
            revision="a" * 40, deployment="gpu-staging", dataset="bilingual-holdout-v1",
            private_session=None, private_quality=None, managed_session=None, managed_quality=None,
            recovery=None, staging=None, attestations=None,
            minimum_english=".9", minimum_arabic=".9",
            max_p95_first_delta_ms="1500", max_p95_completion_ms="8000", min_throughput="1", max_recovery_seconds="60",
        )

    def save(self, name, data):
        path = self.root / (name + ".json")
        path.write_text(json.dumps(data))
        setattr(self.args, name, path)

    def hardware_and_quality(self):
        dataset, digest, cases = load_dataset(DATASETS["bilingual-holdout-v1"])
        quality = {"schema_version": 1, "git_revision": self.args.revision, "dataset": dataset,
                   "dataset_sha256": digest, "declared_environment": "operator-approved-endpoint",
                   "declared_capture_id": "f" * 32, "max_output_tokens": 16, "min_exact_match_each_language": ".9",
                   "by_language": {lang: {"attempted": 12, "matched": 12, "completed": 12} for lang in ("en", "ar")},
                   "cases": [{**{key: case[key] for key in ("id", "category", "language")},
                              "outcome": "completed", "exact_match": True} for case in cases]}
        profiles = [
            {"run_label": label, "workload": "synthetic-bilingual", "requests": 8, "concurrency": concurrent,
             "warmup_outcomes": {"completed": 2}, "outcomes": {"completed": 8},
             "exact_match": {lang: {"attempted": 4, "matched": 4} for lang in ("en", "ar")},
             "elapsed_seconds": 4, "successful_requests_per_second": 2,
             "p95_time_to_first_delta_ms": 900, "p95_completion_ms": 3200}
            for label, concurrent in (("baseline", 1), ("concurrent", 2))
        ]
        session = {"provenance": "operator-selected-gpu", "capture_id": "f" * 32, "git_revision": self.args.revision,
                   "declared_model_revision": "example-model", "declared_runtime_revision": "example-runtime",
                   "profiles": profiles, "gpu_telemetry": {"device": {"model": "fixture data for unit test", "memory_total_mib": 24576},
                   "sample_count": 4, "sample_errors": 0, "observed_peak_memory_used_mib": 19000,
                   "observed_peak_utilization_pct": 90}, "declared_session_cost": {
                       "basis": "actual", "scope": "unit-test", "currency": "AED", "amount": "4",
                   }}
        return session, quality

    def test_empty_and_valid_expected_tracks(self):
        pending = build(self.args)
        self.assertEqual(set(pending.checks), set(CHECKS))
        self.assertEqual(set(pending.summary().values()), {"pending"})
        session, quality = self.hardware_and_quality()
        self.save("private_session", session)
        self.save("private_quality", quality)
        self.save("managed_session", {**session, "capture_id": "b" * 32, "provenance": "operator-declared-managed"})
        self.save("managed_quality", {**quality, "declared_capture_id": "b" * 32})
        self.save("recovery", {"declared_capture_id": "f" * 32, "status": "recovered",
                               "baseline_probe_outcome": "completed", "baseline_probe_exact_match": True,
                               "recovery_probe_outcome": "completed",
                               "recovery_probe_exact_match": True, "observed_unready_to_success_seconds": 9,
                               "checkpoint_elapsed_seconds": {
                                   "baseline_inference_completed": 1, "upstream_unready": 5,
                                   "upstream_ready_after_outage": 12, "post_outage_inference_completed": 14,
                               }})
        value = build(self.args)
        self.assertEqual(value.summary(), {"gpu": "recorded", "recovery_cost": "recorded", "staging": "pending"})

    def test_fixture_evidence_never_satisfies_gpu_or_staging(self):
        session, quality = self.hardware_and_quality()
        self.save("private_session", {**session, "provenance": "protocol-fixture-no-gpu"})
        self.save("private_quality", quality)
        with self.assertRaises(ValueError):
            build(self.args)
        self.args.private_session = self.args.private_quality = None
        self.save("staging", {"environment": "cpu-fixture", "deployment": self.args.deployment,
                              "git_revision": self.args.revision})
        with self.assertRaisesRegex(ValueError, "CPU fixture"):
            build(self.args)

    def test_task_quality_policy_applies_to_both_hosting_endpoints(self):
        session, quality = self.hardware_and_quality()
        self.save("private_session", session)
        self.save("managed_session", {**session, "capture_id": "b" * 32, "provenance": "operator-declared-managed"})
        self.args.minimum_citation = "1"
        for failed_side in ("private", "managed"):
            with self.subTest(failed_side=failed_side):
                for side, capture_id in (("private", "f" * 32), ("managed", "b" * 32)):
                    report = deepcopy(quality)
                    report["declared_capture_id"] = capture_id
                    if side == failed_side:
                        report["by_language"]["ar"]["matched"] = 11
                        case = next(row for row in report["cases"]
                                    if row["category"] == "citation" and row["language"] == "ar")
                        case["exact_match"] = False
                    self.save(f"{side}_quality", report)
                checks = build(self.args).checks
                quality_check = checks["Bilingual model quality"]
                self.assertEqual(quality_check.status, "failed" if failed_side == "private" else "passed")
                if failed_side == "private":
                    self.assertIn("AR 3/4 (failed)", quality_check.detail)
                self.assertEqual(checks["Matched hosting comparison"].status, "failed")
                self.assertIn(failed_side.capitalize(), checks["Matched hosting comparison"].detail)
                self.assertEqual(checks["Attributable cost"].status, "failed")

    def test_measured_evidence_cannot_be_entered_as_an_attestation(self):
        report = build(self.args).model_dump(mode="json")
        report["checks"]["GPU hardware measurements"]["status"] = "attested"
        with self.assertRaises(ValueError):
            ProductionReview.model_validate(report)
