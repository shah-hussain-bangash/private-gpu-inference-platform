"""Synthetic stage archives and mock CLI decisions; no serving requests."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

from rehearsal import retained_stage_failure as audit


class RetainedStageTests(unittest.TestCase):
    def observation(self, stage="stable", decision="allow", *, failed=False):
        cases = [
            {"id": "synthetic-en", "language": "en", "category": "citation",
             "outcome": "client_timeout" if failed else "completed", "exact_match": not failed,
             "PRIVATE": "not-exported"},
            {"id": "synthetic-ar", "language": "ar", "category": "citation",
             "outcome": "completed", "exact_match": True},
        ]
        report = {"git_revision": audit.PIN["tested_merge_revision"], "cases": cases}
        tally = {"en": {"attempted": 1, "completed": int(not failed), "matched": int(not failed)},
                 "ar": {"attempted": 1, "completed": 1, "matched": 1}}
        return {"stage": stage, "unauthenticated_http_status": 401,
                "report": report, "gate": {"decision": decision, "by_language": tally}}

    def bundle(self, observations=None, *, files=None):
        output = io.BytesIO()
        with warnings.catch_warnings(), zipfile.ZipFile(output, "w", zipfile.ZIP_STORED) as archive:
            warnings.simplefilter("ignore", UserWarning)
            if files is None:
                files = [(f"release-{o['stage']}.json", json.dumps(o).encode())
                         for o in (observations or [self.observation()])]
            for name, data in files:
                archive.writestr(name, data)
        raw = output.getvalue()
        pin = {**audit.PIN, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        meta = {"id": pin["artifact_id"], "size_in_bytes": len(raw),
                "digest": "sha256:" + pin["sha256"], "expired": False,
                "workflow_run": {"id": pin["run_id"], "head_sha": pin["source_revision"]}}
        return raw, meta, pin

    def replay(self, observations):
        by_stage = {o["stage"]: o for o in observations}
        def call(stage, raw):
            self.assertEqual(json.loads(raw), by_stage[stage]["report"])
            gate = deepcopy(by_stage[stage]["gate"])
            gate["input_report_sha256"] = hashlib.sha256(raw).hexdigest()
            return int(gate["decision"] == "block"), gate
        return call

    def test_expected_negative_candidate_is_not_a_localized_failure(self):
        observations = [self.observation(), self.observation("candidate", "block", failed=True)]
        raw, meta, pin = self.bundle(observations)
        result = audit.audit_archive(raw, meta, self.replay(observations), expected=pin)
        self.assertEqual(result["unexpected_gate_stages"], [])
        self.assertEqual(result["localization"], "not_localized_by_saved_gates")
        self.assertTrue(result["archive_crc_checked"])
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertFalse(result["original_workflow_failure_overridden"])

    def test_unexpected_required_gate_block_retains_case_and_language(self):
        observations = [self.observation(),
                        self.observation("promotion-restored", "block", failed=True)]
        raw, meta, pin = self.bundle(observations)
        result = audit.audit_archive(raw, meta, self.replay(observations), expected=pin)
        self.assertEqual(result["unexpected_gate_stages"], ["promotion-restored"])
        row = result["saved_release_observations"][1]
        self.assertEqual(row["replayed_exit"], 1)
        self.assertEqual(row["failed_cases"], [{
            "case_id": "synthetic-en", "language": "en", "category": "citation",
            "outcome": "client_timeout", "exact_match": False,
        }])
        self.assertFalse(result["root_cause_established"])
        self.assertNotIn("ConnectTimeout", json.dumps(result))

    def test_fixed_digest_size_source_run_and_expiry_are_required(self):
        raw, meta, pin = self.bundle()
        cases = [
            (raw + b"x", meta), (raw, {**meta, "expired": True}),
            (raw, {**meta, "id": 0}), (raw, {**meta, "digest": "sha256:" + "0" * 64}),
            (raw, {**meta, "workflow_run": {"id": 0, "head_sha": pin["source_revision"]}}),
            (raw, {**meta, "workflow_run": {"id": pin["run_id"], "head_sha": "0" * 40}}),
        ]
        for data, metadata in cases:
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                audit.audit_archive(data, metadata, lambda *_: self.fail("must not replay"), expected=pin)

    def test_archive_paths_duplicates_bounds_and_missing_reports_are_rejected(self):
        data = json.dumps(self.observation()).encode()
        cases = [
            [("../escape", b"x")], [("/absolute", b"x")], [("back\\slash", b"x")],
            [("release-stable.json", data), ("release-stable.json", data)],
            [("first/release-stable.json", data), ("second/release-stable.json", data)],
            [("unrelated.log", b"PRIVATE")],
        ]
        for files in cases:
            with self.subTest(files=files), self.assertRaises(ValueError):
                raw, meta, pin = self.bundle(files=files)
                audit.audit_archive(raw, meta, lambda *_: self.fail("must not replay"), expected=pin)
        raw, meta, pin = self.bundle()
        with patch.object(audit, "MAX_MEMBER", 1), self.assertRaises(ValueError):
            audit.audit_archive(raw, meta, lambda *_: self.fail("must not replay"), expected=pin)

    def test_bad_contract_revision_or_replayed_decision_cannot_pass(self):
        good = self.observation()
        for field, value in (("stage", "candidate"), ("unauthenticated_http_status", 200)):
            bad = {**good, field: value}
            raw, meta, pin = self.bundle(files=[("release-stable.json", json.dumps(bad).encode())])
            with self.subTest(field=field), self.assertRaises(ValueError):
                audit.audit_archive(raw, meta, lambda *_: self.fail("must not replay"), expected=pin)
        bad = deepcopy(good)
        bad["report"]["git_revision"] = "0" * 40
        raw, meta, pin = self.bundle([bad])
        with self.assertRaises(ValueError):
            audit.audit_archive(raw, meta, self.replay([bad]), expected=pin)
        raw, meta, pin = self.bundle([good])
        for response in ((2, {}), (0, {"decision": "allow", "input_report_sha256": "0" * 64})):
            with self.subTest(response=response), self.assertRaises(ValueError):
                audit.audit_archive(raw, meta, lambda *_: response, expected=pin)

    def test_original_gate_child_is_bounded_and_uses_exact_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reply = subprocess.CompletedProcess([], 1, stdout=b'{"decision":"block"}', stderr=b"")
            with patch.object(audit.subprocess, "run", return_value=reply) as run:
                result = audit.original_gate_replayer(root, root)("stable", b"{}")
                self.assertEqual(result, (1, {"decision": "block"}))
                self.assertEqual(run.call_args.kwargs["timeout"], 15)
                args = run.call_args.args[0]
                self.assertEqual(args[args.index("--revision") + 1], audit.PIN["tested_merge_revision"])
                self.assertEqual(args[args.index("--minimum-english") + 1], "1")
                self.assertEqual(args[args.index("--minimum-arabic") + 1], "1")
            with patch.object(audit.subprocess, "run", side_effect=subprocess.TimeoutExpired("gate", 15)):
                with self.assertRaises(subprocess.TimeoutExpired):
                    audit.original_gate_replayer(root, root)("rollback", b"{}")

    def test_invalid_json_and_numeric_exact_flag_are_rejected(self):
        good = self.observation()
        for raw_json in (b'{"stage":"stable","stage":"stable"}', b'{"x":NaN}'):
            raw, meta, pin = self.bundle(files=[("release-stable.json", raw_json)])
            with self.assertRaises(ValueError):
                audit.audit_archive(raw, meta, lambda *_: self.fail("must not replay"), expected=pin)
        bad = deepcopy(good)
        bad["report"]["cases"][0]["exact_match"] = 1
        raw, meta, pin = self.bundle([bad])
        with self.assertRaises(ValueError):
            audit.audit_archive(raw, meta, self.replay([bad]), expected=pin)
