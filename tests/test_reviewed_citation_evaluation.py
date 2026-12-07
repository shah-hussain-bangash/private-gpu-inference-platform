import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from rehearsal.reviewed_citation_evaluation import evaluate, main


FACT = {"record_id": "fixture-only-reference", "field": "amount", "value": "fixture-only-value"}


def case(language, expected, *source_ids):
    return {
        "language": language,
        "claim": FACT,
        "evidence": [{"source_id": source_id, "fact": FACT} for source_id in source_ids],
        "expected_source": expected,
    }


def manifest(*cases):
    return {"schema_version": 1, "cases": list(cases)}


class ReviewedCitationEvaluationTests(unittest.TestCase):
    def run_cli(self, content=None):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture-only-file.json"
            if content is not None:
                path.write_text(content, encoding="utf-8")
            output, errors = io.StringIO(), io.StringIO()
            with (
                patch.object(sys, "argv", ["reviewed-citation", str(path)]),
                contextlib.redirect_stdout(output),
                contextlib.redirect_stderr(errors),
            ):
                try:
                    code = main()
                except SystemExit as error:
                    code = error.code
            return code, output.getvalue(), errors.getvalue()

    def test_counts_each_disposition_across_language_cohorts(self):
        report = evaluate(manifest(
            case("en", "S10", "S10"),
            case("en", "S10", "S11"),
            case("ar", "S10"),
            case("ar", None, "S10", "S11"),
            case("mixed", None, "S10"),
        ))
        self.assertEqual(report["overall"], {
            "cases": 5, "expected_source": 3, "expected_review": 2,
            "correct_citation": 1, "wrong_citation": 1, "supported_withheld": 1,
            "unresolved_withheld": 1, "unresolved_accepted": 1, "routed_to_review": 2,
        })
        self.assertEqual(report["by_language"]["en"]["wrong_citation"], 1)
        self.assertEqual(report["by_language"]["ar"]["supported_withheld"], 1)
        self.assertEqual(report["by_language"]["mixed"]["unresolved_accepted"], 1)

    def test_cli_outputs_aggregates_and_flags_unsafe_acceptance(self):
        for row, expected_status in (
            (case("ar", "S10", "S10"), 0),
            (case("ar", "S10"), 0),
            (case("ar", None, "S10"), 1),
            (case("ar", "S11", "S10"), 1),
        ):
            with self.subTest(expected_status=expected_status, expected_source=row["expected_source"]):
                code, output, errors = self.run_cli(json.dumps(manifest(row)))
                self.assertEqual(code, expected_status)
                self.assertEqual(errors, "")
                self.assertEqual(json.loads(output)["overall"]["cases"], 1)
                for private in ("S10", "S11", "fixture-only"):
                    self.assertNotIn(private, output)

    def test_cli_rejects_invalid_input_without_echoing_values_or_paths(self):
        for content in (
            None,
            '{"schema_version":1,"schema_version":1,"cases":[]}',
            '{"schema_version":1,"cases":[',
            json.dumps(manifest(case("en", "fixture-only-label", "S10"))),
            json.dumps(manifest(case("en", "S10", "fixture-only-label"))),
        ):
            with self.subTest(content=content):
                code, output, errors = self.run_cli(content)
                self.assertEqual(code, 2)
                self.assertEqual(output, "")
                self.assertNotIn("fixture-only", errors)

    def test_rejects_bad_manifest_schema_and_case_structure(self):
        for data in (
            {},
            {"schema_version": True, "cases": []},
            manifest(),
            manifest(case("fr", None)),
            manifest({**case("ar", None), "evidence": None}),
            manifest({**case("ar", None), "claim": {**FACT, "value": ""}}),
            manifest({**case("ar", None), "claim": {**FACT, "value": 10}}),
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                evaluate(data)
