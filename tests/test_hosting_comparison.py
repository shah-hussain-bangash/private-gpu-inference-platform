import unittest

from rehearsal.compare_hosting import compare


def example(name, cost):
    private = name == "private"
    capture_id = ("a" if private else "b") * 32
    revision = "c" * 40
    session = {
        "capture_id": capture_id,
        "git_revision": revision,
        "provenance": "operator-selected-gpu" if private else "operator-declared-managed",
        "gpu_telemetry": {"device": {"model": "fixture"}} if private else None,
        "declared_model_revision": "fixture-model",
        "declared_runtime_revision": "fixture-runtime",
        "profiles": [
            {"run_label": label, "workload": "test", "requests": 20, "concurrency": concurrency,
             "warmup_outcomes": {"completed": 2}, "outcomes": {"completed": 20},
             "exact_match": {lang: {"attempted": 10, "matched": 10} for lang in ("en", "ar")},
             "elapsed_seconds": 10,
             "p95_time_to_first_delta_ms": 300, "successful_requests_per_second": 2}
            for label, concurrency in (("baseline", 1), ("concurrent", 2))
        ],
        "declared_session_cost": {"amount": cost, "currency": "AED", "basis": "actual", "scope": "two-profiles"},
    }
    quality = {
        "declared_capture_id": capture_id, "git_revision": revision,
        "dataset_sha256": "d" * 64, "declared_environment": "operator-approved-endpoint",
        "min_exact_match_each_language": "1",
        "by_language": {lang: {"matched": 9, "attempted": 9, "completed": 9} for lang in ("ar", "en")},
    }
    return session, quality


class HostingComparisonTests(unittest.TestCase):
    def review(self, private, managed):
        return compare(*private, *managed, max_p95="500", min_throughput="1")

    def test_cost_is_normalized_only_for_comparable_runs(self):
        private, managed = example("private", "8"), example("managed", "12")
        report = self.review(private, managed)
        self.assertEqual(report["status"], "lower_measured_cost_private")
        self.assertEqual(report["cost_per_1000_measured_successes"], {
            "currency": "AED", "private": "200.0000", "managed": "300.0000",
        })
        managed[0]["declared_session_cost"]["scope"] = "different-scope"
        report = self.review(private, managed)
        self.assertEqual(report["status"], "both_eligible_cost_unverified")
        self.assertIsNone(report["cost_per_1000_measured_successes"])

    def test_cheaper_private_endpoint_cannot_hide_arabic_regression(self):
        private, managed = example("private", "8"), example("managed", "12")
        private[1]["by_language"]["ar"]["matched"] = 8
        self.assertEqual(self.review(private, managed)["status"], "only_managed_meets_thresholds")

    def test_load_failure_and_excess_latency_remove_eligibility(self):
        private, managed = example("private", "8"), example("managed", "12")
        private[0]["profiles"][1]["outcomes"] = {"completed": 19, "http_503": 1}
        private[0]["profiles"][1]["exact_match"]["ar"]["matched"] = 9
        private[0]["profiles"][1]["successful_requests_per_second"] = 1.9
        managed[0]["profiles"][1]["p95_time_to_first_delta_ms"] = 900
        self.assertEqual(self.review(private, managed)["status"], "neither_meets_thresholds")

    def test_rejects_fixture_provenance_and_mismatched_corpus_or_capture(self):
        for index, key, value in (
            (0, "provenance", "protocol-fixture-no-gpu"),
            (1, "dataset_sha256", "e" * 64),
            (1, "declared_capture_id", "e" * 32),
            (1, "max_output_tokens", 64),
        ):
            with self.subTest(key=key):
                private, managed = example("private", "8"), example("managed", "12")
                managed[index][key] = value
                with self.assertRaises(ValueError):
                    self.review(private, managed)
