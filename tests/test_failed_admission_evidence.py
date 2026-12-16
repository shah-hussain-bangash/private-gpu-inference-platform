"""Replay retained failures, not requests; fixture gates must remain blocked."""

from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from rehearsal.evaluate import DATASETS
from rehearsal.promotion_traffic_gate import assess as assess_traffic
from rehearsal.release_gate import assess as assess_release


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'evidence/kubernetes-retirement-failure-49733447519.zip'


class FailedAdmissionEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.assertEqual(sha256(ARCHIVE.read_bytes()).hexdigest(),
                         '567839c9e744385f8e3d84787502215de18d2f6f54cb24dd9c77708fb8788bc1')

    def test_post_retirement_timeout_remains_a_blocked_release(self):
        with zipfile.ZipFile(ARCHIVE) as archive:
            original = json.loads(archive.read('release-after-retirement.json'))
        decision = assess_release(
            original['report'], dataset_path=DATASETS['bilingual-holdout-v1'],
            revision='44ca196908c4cd74bef7adca2598e36d7bbf36ac',
            environment='protocol-fixture', max_output_tokens=16, minima={'en': '1', 'ar': '1'},
        )
        self.assertEqual(decision, original['gate'])
        self.assertEqual(decision['decision'], 'block')
        self.assertEqual(decision['by_language']['en']['completed'], 12)
        self.assertEqual(decision['by_language']['ar']['completed'], 11)
        failures = [case for case in original['report']['cases'] if case['outcome'] != 'completed']
        self.assertEqual([case['id'] for case in failures], ['holdout-supplier-02-ar'])
        self.assertEqual(failures[0]['outcome'], 'client_timeout')

    def test_continuous_caller_timeout_remains_blocked_with_matching_checkpoint(self):
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(ARCHIVE) as archive:
            root = Path(directory)
            # Copy an explicit allowlist; archive paths never drive file creation.
            for name in ('promotion-caller-observations.json',
                         'promotion-correlation/kind-promotion-phases.progress.jsonl'):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))
            decision = assess_traffic(root)
        expected = json.loads((ROOT / 'evidence/promotion-traffic-block-49733447519.json').read_bytes())
        self.assertEqual(decision, expected)
        self.assertEqual(decision['decision'], 'block')
        self.assertEqual(decision['computed_summary']['request_outcomes'],
                         {'completed': 395, 'client_timeout': 1})
        self.assertEqual([key for key, passed in decision['checks'].items() if not passed],
                         ['all_requests_complete'])


if __name__ == '__main__':
    unittest.main()
