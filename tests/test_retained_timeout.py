"""Owned in-memory ZIPs and mock gate outputs; no live artifact or inference."""
from copy import deepcopy
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

from rehearsal import retained_timeout as audit


class RetainedTimeoutTests(unittest.TestCase):
    def setUp(self):
        def request(lang, start, end, outcome):
            return {
                "language": lang, "started_seconds": start, "completed_seconds": end,
                "outcome": outcome, "exact_match": outcome == "completed",
                "diagnostic": {
                    "probe_id": "a" * 32, "events_dropped": 0,
                    "PRIVATE": "must-not-export",
                    "events": [
                        {"event": "connection.connect_tcp.failed", "elapsed_ms": 300,
                         "exception_type": "ConnectTimeout", "PRIVATE": "must-not-export"},
                        {"event": "PRIVATE-EVENT", "elapsed_ms": 0},
                    ],
                },
            }
        self.caller = {
            "schema_version": 1, "scenario": "promotion", "caller_loops": 2,
            "request_timeout_seconds": 1.0,
            "probed_case_ids": ["holdout-source-01-ar", "holdout-source-01-en"],
            "phase_elapsed_seconds": dict(zip(audit.PHASES, (0, 2, 3, 4, 5, 6))),
            "samples": [
                {"worker": 1, "started_seconds": .1, "completed_seconds": .5,
                 "requests": [request("ar", .1, .2, "completed"),
                              request("en", .2, .5, "client_timeout")]},
                {"worker": 2, "started_seconds": 3.1, "completed_seconds": 3.4,
                 "requests": [request("ar", 3.1, 3.2, "completed"),
                              request("en", 3.2, 3.4, "completed")]},
            ],
            "summary": {
                "sample_pairs": 2, "incomplete_pairs": 1, "incorrect_pairs": 0,
                "correct_pairs": 1, "request_outcomes": {"completed": 3, "client_timeout": 1},
                "rollback_marker_to_correct_pair_seconds": None,
            },
        }
        self.files = {
            audit.CALLER: json.dumps(self.caller).encode(),
            audit.CHECKPOINT: b'{"type":"synthetic-checkpoint"}\n',
        }

    def bundle(self, files=None):
        output = io.BytesIO()
        with warnings.catch_warnings(), zipfile.ZipFile(output, "w", zipfile.ZIP_STORED) as archive:
            warnings.simplefilter("ignore", UserWarning)
            for name, data in (self.files.items() if files is None else files):
                archive.writestr(name, data)
        return self.pin(output.getvalue())

    def pin(self, raw):
        pin = {**audit.PIN, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        metadata = {
            "id": pin["artifact_id"], "size_in_bytes": pin["size"],
            "digest": "sha256:" + pin["sha256"], "expired": False,
            "workflow_run": {"id": pin["run_id"], "head_sha": pin["source_revision"]},
        }
        return raw, metadata, pin

    def gate(self, receipt):
        return {
            "decision": "block", "input_sha256": receipt["selected_sha256"],
            "computed_summary": self.caller["summary"], "request_count": 4,
            "by_language": {
                "ar": {"attempted": 2, "completed": 2, "matched": 2},
                "en": {"attempted": 2, "completed": 1, "matched": 1},
            },
            "checks": {k: k != "all_requests_complete" for k in audit.CHECKS},
        }

    def inspect(self):
        raw, metadata, pin = self.bundle()
        return audit.archive_inputs(raw, metadata, expected=pin)

    def test_pinned_archive_crc_and_unique_suffix_selection(self):
        files = [("root/" + name, data) for name, data in self.files.items()]
        files.append(("root/unrelated.log", b"PRIVATE-unrelated"))
        raw, metadata, pin = self.bundle(files)
        selected, receipt = audit.archive_inputs(raw, metadata, expected=pin)
        self.assertEqual(selected, self.files)
        self.assertTrue(receipt["crc_checked"])
        self.assertEqual(receipt["archive_sha256"], pin["sha256"])
        self.assertEqual(receipt["member_count"], 3)
        self.assertNotIn("PRIVATE", json.dumps(receipt))

    def test_archive_digest_and_metadata_must_match_pin(self):
        raw, metadata, pin = self.bundle()
        cases = [
            (raw + b"x", metadata),
            (raw, {**metadata, "id": 1}),
            (raw, {**metadata, "expired": True}),
            (raw, {**metadata, "digest": "sha256:" + "0" * 64}),
            (raw, {**metadata, "workflow_run": {"id": 1, "head_sha": pin["source_revision"]}}),
            (raw, {**metadata, "workflow_run": {"id": pin["run_id"], "head_sha": "0" * 40}}),
        ]
        for data, meta in cases:
            with self.subTest(meta=meta), self.assertRaises(ValueError):
                audit.archive_inputs(data, meta, expected=pin)

    def test_unsafe_duplicate_missing_and_ambiguous_members_are_rejected(self):
        base = list(self.files.items())
        cases = [
            base + [("../outside", b"x")], base + [("/absolute", b"x")],
            base + [("back\\slash", b"x")], base + [base[0]],
            base + [("second/" + audit.CALLER, b"{}")], base[:1],
        ]
        for files in cases:
            with self.subTest(names=[n for n, _ in files]), self.assertRaises(ValueError):
                raw, metadata, pin = self.bundle(files)
                audit.archive_inputs(raw, metadata, expected=pin)

    def test_archive_count_and_declared_size_limits_are_enforced(self):
        raw, metadata, pin = self.bundle()
        for key in ("MAX_MEMBERS", "MAX_TOTAL", "MAX_MEMBER", "MAX_ARCHIVE"):
            with self.subTest(limit=key), patch.object(audit, key, 1), self.assertRaises(ValueError):
                audit.archive_inputs(raw, metadata, expected=pin)

    def test_crc_corruption_is_rejected_even_with_matching_outer_digest(self):
        raw, _, _ = self.bundle()
        marker = b'{"schema_version": 1'
        self.assertIn(marker, raw)
        damaged = raw.replace(marker, b'{"schema_version": 2', 1)
        damaged, metadata, pin = self.pin(damaged)
        with self.assertRaises(ValueError):
            audit.archive_inputs(damaged, metadata, expected=pin)

    def test_sanitized_failure_report_preserves_block_and_trace_location(self):
        selected, receipt = self.inspect()
        result = audit.summarize(selected, receipt, self.gate(receipt))
        self.assertEqual(result["original_gate_decision"], "block")
        self.assertEqual(result["failed_gate_checks"], ["all_requests_complete"])
        self.assertEqual(result["request_outcomes"], {"completed": 3, "client_timeout": 1})
        failure = result["failure"]
        self.assertEqual((failure["language"], failure["case_id"]), ("en", "holdout-source-01-en"))
        self.assertEqual(failure["probe_id"], "a" * 32)
        self.assertEqual(failure["window_by_request_start"], "baseline")
        self.assertTrue(failure["pair_ended_before_or_at_promotion_request"])
        self.assertEqual(failure["duration_ms_from_rounded_timestamps"], 300)
        self.assertEqual(failure["caller_events"], [{
            "event": "connection.connect_tcp.failed", "elapsed_ms": 300,
            "exception_type": "ConnectTimeout",
        }])
        self.assertFalse(result["root_cause_established"])
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_gate_allow_wrong_hash_counts_and_ambiguous_checks_are_rejected(self):
        selected, receipt = self.inspect()
        good = self.gate(receipt)
        cases = [
            {**good, "decision": "allow"}, {**good, "input_sha256": {}},
            {**good, "request_count": 5}, {**good, "by_language": {}},
            {**good, "computed_summary": {}},
            {**good, "checks": {**good["checks"], "all_requests_complete": 0}},
        ]
        for gate in cases:
            with self.subTest(gate=gate), self.assertRaises(ValueError):
                audit.summarize(selected, receipt, gate)
        bad = deepcopy(self.caller)
        bad["samples"][0]["requests"][1]["diagnostic"]["events_dropped"] = "PRIVATE"
        with self.assertRaises(ValueError):
            audit.summarize({**selected, audit.CALLER: json.dumps(bad).encode()}, receipt, good)

    def test_cli_prepares_only_selected_files_refuses_overwrite_and_reports(self):
        raw, metadata, pin = self.bundle()
        original = audit.archive_inputs
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive_path, meta_path = root / "original.zip", root / "meta.json"
            archive_path.write_bytes(raw)
            meta_path.write_text(json.dumps(metadata), encoding="utf-8")
            destination = root / "selection"
            with patch.object(audit, "archive_inputs",
                              side_effect=lambda r, m: original(r, m, expected=pin)):
                audit.main(["prepare", str(archive_path), str(meta_path), str(destination)])
                self.assertEqual((destination / audit.CALLER).read_bytes(), self.files[audit.CALLER])
                self.assertEqual((destination / audit.CHECKPOINT).read_bytes(), self.files[audit.CHECKPOINT])
                error = io.StringIO()
                with redirect_stderr(error), self.assertRaises(SystemExit) as caught:
                    audit.main(["prepare", str(archive_path), str(meta_path), str(destination)])
                self.assertEqual(caught.exception.code, 2)
                self.assertEqual(error.getvalue(), "Retained incident could not be verified.\n")
                _, receipt = original(raw, metadata, expected=pin)
                gate_path = root / "gate.json"
                gate_path.write_text(json.dumps(self.gate(receipt)), encoding="utf-8")
                output = io.StringIO()
                with redirect_stdout(output):
                    audit.main(["report", str(archive_path), str(meta_path), str(gate_path)])
                self.assertEqual(json.loads(output.getvalue())["original_gate_decision"], "block")

    def test_strict_json_refuses_duplicate_keys_and_nonfinite_values(self):
        for raw in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":1e999}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                audit.strict_json(raw)
