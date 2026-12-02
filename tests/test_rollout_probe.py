import unittest

from rehearsal.rollout_probe import summarize


def pair(started, completed, english, arabic):
    return {
        "started": started, "completed": completed,
        "requests": [{"outcome": outcome, "exact_match": exact} for outcome, exact in (english, arabic)],
    }


class RolloutProbeTests(unittest.TestCase):
    def test_counts_transport_and_wrong_answers_separately(self):
        correct = ("completed", True)
        wrong = ("completed", False)
        failed = ("client_timeout", False)
        values = [
            pair(0, 1, correct, correct),
            pair(1, 2, correct, wrong),
            pair(2, 4, failed, correct),
            pair(4, 6, correct, correct),
            pair(6, 7, correct, correct),
        ]
        report = summarize({"rollback_requested": 5}, values)
        self.assertEqual(report["request_outcomes"], {"completed": 9, "client_timeout": 1})
        self.assertEqual(report["incomplete_pairs"], 1)
        self.assertEqual(report["incorrect_pairs"], 1)
        self.assertEqual(report["correct_pairs"], 3)
        self.assertEqual(report["rollback_marker_to_correct_pair_seconds"], 2)
        self.assertIsNone(summarize({"rollback_requested": 8}, values)["rollback_marker_to_correct_pair_seconds"])
        isolated = summarize({"candidate_rejected": 5}, values)
        self.assertEqual(isolated["sample_pairs"], 5)
        self.assertIsNone(isolated["rollback_marker_to_correct_pair_seconds"])
