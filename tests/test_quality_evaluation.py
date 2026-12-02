import json
import tempfile
import unittest
from pathlib import Path

import httpx

from rehearsal.evaluate import DATASET, evaluate, load_dataset, parse_threshold


class QualityEvaluationTests(unittest.IsolatedAsyncioTestCase):
    async def score(self, *, wrong_id=None, failed_id=None, threshold=None):
        _, _, cases = load_dataset()
        fixtures = {case["prompt"]: case for case in cases}

        def handler(request):
            payload = json.loads(request.content)
            case = fixtures[payload["messages"][0]["content"]]
            if case["id"] == failed_id:
                return httpx.Response(503)
            answer = "wrong" if case["id"] == wrong_id else case["expected"]
            frames = ({"type": "delta", "delta": answer}, {"type": "completed"})
            body = "".join("data: " + json.dumps(frame) + "\n\n" for frame in frames)
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, text=body)

        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handler),
        ) as client:
            return await evaluate(
                client, label="test", revision="a" * 40, environment="protocol-fixture",
                threshold=parse_threshold(threshold),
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
