import json
import tempfile
import unittest
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import httpx

from rehearsal.evaluate import (
    DATASET, DATASETS, PROMPT_VARIANTS, classify_output, evaluate, load_dataset, parse_threshold,
)
from rehearsal.release_gate import assess


class QualityEvaluationTests(unittest.IsolatedAsyncioTestCase):
    async def score(self, *, wrong_id=None, wrong_output="wrong", failed_id=None,
                    threshold=None, trace=False, environment="protocol-fixture", max_output_tokens=16,
                    dataset_path=DATASET, prompt_variant="baseline"):
        _, _, cases = load_dataset(dataset_path)
        prefixes = PROMPT_VARIANTS[prompt_variant]
        fixtures = {prefixes[case["category"]] + case["prompt"]: case for case in cases}

        def handler(request):
            payload = json.loads(request.content)
            self.assertEqual(payload["max_tokens"], max_output_tokens)
            case = fixtures[payload["messages"][0]["content"]]
            if case["id"] == failed_id:
                return httpx.Response(503)
            answer = wrong_output if case["id"] == wrong_id else case["expected"]
            frames = ({"type": "delta", "delta": answer}, {"type": "completed"})
            body = "".join("data: " + json.dumps(frame) + "\n\n" for frame in frames)
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=body)

        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handler),
        ) as client:
            return await evaluate(
                client, label="test", revision="a" * 40, environment=environment,
                threshold=parse_threshold(threshold), trace=trace, max_output_tokens=max_output_tokens,
                dataset_path=dataset_path, prompt_variant=prompt_variant,
            )

    async def test_one_language_regression_fails_the_gate(self):
        report = await self.score(wrong_id="cite-02-ar", threshold="1")
        self.assertEqual(report["status"], "threshold_missed")
        self.assertEqual(report["by_language"]["en"], {"attempted": 9, "completed": 9, "matched": 9})
        self.assertEqual(report["by_language"]["ar"], {"attempted": 9, "completed": 9, "matched": 8})
        self.assertEqual(report["by_category"]["citation"]["ar"]["matched"], 2)
        self.assertEqual(report["dataset_sha256"], load_dataset()[1])

    async def test_incomplete_serving_cannot_pass_even_a_zero_threshold(self):
        report = await self.score(failed_id="abstain-01-en", threshold="0")
        self.assertEqual(report["status"], "incomplete_serving")
        self.assertEqual(report["by_language"]["en"], {"attempted": 9, "completed": 8, "matched": 8})

    async def test_perfect_fixture_distinguishes_measurement_and_gate(self):
        self.assertEqual((await self.score())["status"], "measured_only")
        self.assertEqual((await self.score(threshold="1"))["status"], "threshold_met")

    async def test_diagnostics_keep_strict_score_and_are_opt_in(self):
        default = await self.score(wrong_id="extract-01-ar", wrong_output="١٢", threshold="1")
        traced = await self.score(wrong_id="extract-01-ar", wrong_output="١٢", threshold="1", trace=True)
        self.assertEqual(default["by_language"], traced["by_language"])
        self.assertEqual(traced["status"], "threshold_missed")
        self.assertNotIn("diagnostics_by_language", default)
        self.assertNotIn("synthetic_observed_output", default["cases"][0])
        self.assertEqual(traced["diagnostics_by_language"]["ar"], {"recognized_format_variant": 1, "exact": 8})
        with self.assertRaisesRegex(ValueError, "limited"):
            await self.score(trace=True, environment="operator-approved-endpoint")

    def test_format_classification_is_conservative(self):
        self.assertEqual(classify_output("الإجابة: «١٢»", "12"), "recognized_format_variant")
        self.assertEqual(classify_output("Answer: S2", "S2"), "recognized_format_variant")
        self.assertEqual(classify_output("12 or 30", "12"), "different_output")
        self.assertEqual(classify_output("Answer: S3", "S2"), "different_output")

    async def test_output_budget_is_forwarded_and_recorded(self):
        report = await self.score(max_output_tokens=64)
        self.assertEqual(report["max_output_tokens"], 64)
        self.assertEqual(report["by_language"]["ar"]["matched"], 9)
        with self.assertRaisesRegex(ValueError, "token budget"):
            await self.score(max_output_tokens=129)

    async def test_bilingual_candidate_preserves_strict_scoring_and_frozen_corpus(self):
        dataset_path = DATASETS["bilingual-workstation-challenge-v1"]
        baseline = await self.score(dataset_path=dataset_path, prompt_variant="task-routed")
        candidate = await self.score(
            dataset_path=dataset_path, prompt_variant="procurement-bilingual",
            wrong_id="fresh-inspection-ar", wrong_output="S71",
        )
        self.assertEqual(candidate["dataset_sha256"], baseline["dataset_sha256"])
        self.assertEqual(candidate["max_output_tokens"], baseline["max_output_tokens"])
        self.assertNotEqual(candidate["prompt_rules_sha256"], baseline["prompt_rules_sha256"])
        self.assertEqual(candidate["by_category"]["citation"]["ar"]["matched"], 2)
        self.assertEqual(candidate["prompt_variant"], "procurement-bilingual")

    async def test_holdout_is_disjoint_and_uses_the_same_scoring(self):
        path = DATASETS["bilingual-holdout-v1"]
        _, baseline_digest, baseline = load_dataset()
        _, digest, holdout = load_dataset(path)
        for field in ("id", "prompt"):
            self.assertTrue({row[field] for row in baseline}.isdisjoint(row[field] for row in holdout))
        self.assertNotEqual(digest, baseline_digest)
        report = await self.score(dataset_path=path, wrong_id="holdout-uncertainty-03-ar", wrong_output="UNKNOWN")
        self.assertEqual(report["dataset_sha256"], digest)
        self.assertEqual(report["by_language"]["ar"], {"attempted": 12, "completed": 12, "matched": 11})
        self.assertEqual(report["by_category"]["abstention"]["ar"]["attempted"], 4)

    async def test_release_gate_blocks_valid_looking_arabic_error(self):
        good = await self.score()
        bad = await self.score(wrong_id="cite-02-ar", wrong_output="S4")
        strict = {"en": Decimal("1"), "ar": Decimal("1")}
        args = dict(dataset_path=DATASET, revision="a" * 40, environment="protocol-fixture",
                    max_output_tokens=16, minima=strict)
        self.assertEqual(assess(good, **args)["decision"], "allow")
        decision = assess(bad, **args)
        self.assertEqual(decision["decision"], "block")
        self.assertTrue(decision["by_language"]["en"]["accuracy_threshold_met"])
        self.assertFalse(decision["by_language"]["ar"]["accuracy_threshold_met"])
        args["minima"] = {**strict, "ar": Decimal("0.88")}
        self.assertEqual(assess(bad, **args)["decision"], "allow")
        args["minima"] = {**strict, "ar": Decimal("-0.01")}
        with self.assertRaisesRegex(ValueError, "threshold"):
            assess(bad, **args)

    async def test_release_gate_requires_complete_and_consistent_evidence(self):
        args = dict(dataset_path=DATASET, revision="a" * 40, environment="protocol-fixture",
                    max_output_tokens=16, minima={"en": Decimal("0"), "ar": Decimal("0")})
        bad = await self.score(failed_id="abstain-01-en")
        self.assertEqual(assess(bad, **args)["decision"], "block")
        for key, value in (("git_revision", "b" * 40), ("max_output_tokens", 64),
                           ("dataset_sha256", "b" * 64), ("declared_environment", "cpu-model")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                assess({**bad, key: value}, **args)
        false_summary = deepcopy(bad)
        false_summary["by_language"]["en"]["completed"] = 9
        with self.assertRaisesRegex(ValueError, "summary"):
            assess(false_summary, **args)
        duplicate = {**bad, "cases": [bad["cases"][1], *bad["cases"][1:]]}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            assess(duplicate, **args)

    async def test_category_gate_blocks_independently_of_language_totals(self):
        report = await self.score(wrong_id="cite-02-ar")
        args = dict(dataset_path=DATASET, revision="a" * 40, environment="protocol-fixture",
                    max_output_tokens=16, minima={"en": "0.8", "ar": "0.8"})
        overall = assess(report, **args)
        self.assertEqual(overall["decision"], "allow")
        self.assertIsNone(overall["by_category"]["citation"]["ar"]["accuracy_threshold_met"])
        decision = assess(report, **args, category_minima={"citation": "0.8"})
        self.assertEqual(decision["decision"], "block")
        self.assertTrue(decision["by_category"]["citation"]["en"]["accuracy_threshold_met"])
        self.assertFalse(decision["by_category"]["citation"]["ar"]["accuracy_threshold_met"])
        self.assertEqual(decision["by_category"]["citation"]["ar"]["matched"], 2)
        self.assertEqual(assess(report, **args, category_minima={"citation": "0.66"})["decision"], "allow")
        for policy in ({"citation": "1.1"}, {"unknown": "0.8"}):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                assess(report, **args, category_minima=policy)
        report["by_category"]["citation"]["ar"]["matched"] = 3
        with self.assertRaisesRegex(ValueError, "category summary"):
            assess(report, **args, category_minima={"citation": "0.8"})

    def test_dataset_requires_intact_pairs_and_threshold_is_bounded(self):
        incomplete = json.loads(DATASET.read_text())
        incomplete["cases"].pop()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "incomplete.json"
            path.write_text(json.dumps(incomplete))
            with self.assertRaises(ValueError):
                load_dataset(path)
        for value in ("NaN", "1.01", "-0.01"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_threshold(value)
