"""Synthetic CLI intake comparisons; no endpoint or model is used."""
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from rehearsal import release_gate
from rehearsal.evaluate import DATASET, load_dataset


class ReleaseJsonTests(unittest.TestCase):
    def setUp(self):
        dataset, digest, cases = load_dataset()
        self.report = {
            "schema_version": 1, "git_revision": "a" * 40,
            "dataset": dataset, "dataset_sha256": digest,
            "declared_environment": "protocol-fixture", "max_output_tokens": 16,
            "label": "بيانات اصطناعية",
            "cases": [
                {"id": c["id"], "language": c["language"], "category": c["category"],
                 "outcome": "completed", "exact_match": True}
                for c in cases
            ],
            "by_language": {
                lang: {"attempted": sum(c["language"] == lang for c in cases),
                       "completed": sum(c["language"] == lang for c in cases),
                       "matched": sum(c["language"] == lang for c in cases)}
                for lang in ("en", "ar")
            },
        }

    def raw(self, report=None):
        return json.dumps(self.report if report is None else report, ensure_ascii=False)

    def legacy_decode_and_assess(self, raw):
        # Reproduce main's decoder + unchanged assessment, not an original-revision CLI run.
        return release_gate.assess(
            json.loads(raw), dataset_path=DATASET, revision="a" * 40,
            environment="protocol-fixture", max_output_tokens=16,
            minima={"en": "1", "ar": "1"},
        )["decision"]

    def cli(self, raw, *, missing=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "PRIVATE-PATH-MARKER.json"
            if not missing:
                path.write_bytes(raw.encode("utf-8") if isinstance(raw, str) else raw)
            argv = [
                "release_gate", str(path), "--dataset", "bilingual-v1",
                "--revision", "a" * 40, "--environment", "protocol-fixture",
                "--max-output-tokens", "16", "--minimum-english", "1",
                "--minimum-arabic", "1",
            ]
            output, error = io.StringIO(), io.StringIO()
            with patch("sys.argv", argv), redirect_stdout(output), redirect_stderr(error):
                try:
                    code = release_gate.main()
                except SystemExit as exc:
                    code = exc.code
            return code, output.getvalue(), error.getvalue()

    def assert_rejected(self, raw, *, missing=False):
        code, output, error = self.cli(raw, missing=missing)
        self.assertEqual(code, 2)
        self.assertEqual(output, "")
        self.assertEqual(error, "Invalid release evidence: input could not be verified.\n")
        self.assertNotIn("PRIVATE", error)

    def test_valid_unicode_report_keeps_allow_and_exact_input_digest(self):
        raw = " \n" + self.raw() + "\n"
        code, output, error = self.cli(raw)
        self.assertEqual((code, error), (0, ""))
        decision = json.loads(output)
        self.assertEqual(decision["decision"], "allow")
        self.assertEqual(decision["input_report_sha256"], hashlib.sha256(raw.encode()).hexdigest())
        self.assertEqual(self.legacy_decode_and_assess(raw), "allow")

    def test_valid_quality_failure_remains_block_with_exit_one(self):
        bad = deepcopy(self.report)
        row = bad["cases"][0]
        row["exact_match"] = False
        bad["by_language"][row["language"]]["matched"] -= 1
        raw = self.raw(bad)
        self.assertEqual(self.legacy_decode_and_assess(raw), "block")
        code, output, error = self.cli(raw)
        self.assertEqual((code, error), (1, ""))
        self.assertEqual(json.loads(output)["decision"], "block")

    def test_duplicate_claims_and_escaped_keys_are_rejected(self):
        raw = self.raw()
        for prefix in ('"schema_version":0,', '"\\u0073chema_version":0,'):
            contradictory = "{" + prefix + raw[1:]
            with self.subTest(prefix=prefix):
                self.assertEqual(self.legacy_decode_and_assess(contradictory), "allow")
                self.assert_rejected(contradictory)

    def test_duplicate_case_results_cannot_hide_a_false_label(self):
        raw = self.raw()
        contradictory = raw.replace(
            '"exact_match": true', '"exact_match": false, "exact_match": true', 1,
        )
        self.assertNotEqual(contradictory, raw)
        self.assertEqual(self.legacy_decode_and_assess(contradictory), "allow")
        self.assert_rejected(contradictory)

    def test_duplicate_unknown_nested_metadata_is_also_rejected(self):
        raw = self.raw()[:-1] + ',"diagnostic":{"nested":[{"value":0,"value":1}]}}'
        self.assertEqual(self.legacy_decode_and_assess(raw), "allow")
        self.assert_rejected(raw)

    def test_nonfinite_constants_and_overflow_are_rejected_at_depth(self):
        for value in ("NaN", "Infinity", "-Infinity", "1e999", "-1e999"):
            raw = self.raw()[:-1] + ',"diagnostic":{"nested":[' + value + "]}}"
            with self.subTest(value=value):
                self.assertEqual(self.legacy_decode_and_assess(raw), "allow")
                self.assert_rejected(raw)

    def test_invalid_encoding_syntax_and_structure_produce_no_decision(self):
        for raw in (b"\xff", b"{", b"[]", b"null", b'"PRIVATE-CONTENT-MARKER"'):
            with self.subTest(raw=raw):
                self.assert_rejected(raw)

    def test_missing_file_error_does_not_disclose_input_path(self):
        self.assert_rejected(b"", missing=True)
