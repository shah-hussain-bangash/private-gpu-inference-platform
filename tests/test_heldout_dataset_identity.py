"""Synthetic path-alias checks; never query or approve the real held-out set."""
import json
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.evaluate import DATASET, DATASETS, evaluate


class HeldoutDatasetIdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_review_guard_follows_canonical_and_byte_identical_copies(self):
        with tempfile.TemporaryDirectory() as directory:
            canonical = Path(directory)/'heldout.json'
            payload = json.loads(DATASET.read_bytes())  # Exposed development fixture only.
            payload['dataset'] = 'synthetic-test-heldout'
            canonical.write_text(json.dumps(payload), encoding='utf-8')
            alias = Path(directory)/'copied.json'
            alias.write_bytes(canonical.read_bytes())
            for path in (canonical, alias):
                with self.subTest(path=path.name), patch.dict(DATASETS, {'bilingual-heldout-v2':canonical}), \
                     patch('rehearsal.quality_decision.require_review', side_effect=ValueError('Review pending')) as review, \
                     patch('rehearsal.evaluate.sample', new_callable=AsyncMock,
                           side_effect=AssertionError('Mock request boundary reached without review')) as sample:
                    with self.assertRaisesRegex(ValueError, 'Review pending'):
                        await evaluate(None, label='fixture', revision='a'*40,
                                       environment='protocol-fixture', dataset_path=path)
                    review.assert_called_once_with()
                    sample.assert_not_awaited()

    async def test_same_identity_with_changed_bytes_is_rejected_even_if_review_would_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            canonical, alias = (Path(directory)/name for name in ('heldout.json','changed.json'))
            payload = json.loads(DATASET.read_bytes())
            payload['dataset'] = 'synthetic-test-heldout'
            canonical.write_text(json.dumps(payload), encoding='utf-8')
            payload['cases'][0]['prompt'] += ' Synthetic modification.'
            alias.write_text(json.dumps(payload), encoding='utf-8')
            with patch.dict(DATASETS, {'bilingual-heldout-v2':canonical}), \
                 patch('rehearsal.quality_decision.require_review', return_value={}) as review, \
                 patch('rehearsal.evaluate.sample', new_callable=AsyncMock,
                       side_effect=AssertionError('Mock request boundary reached with changed heldout bytes')) as sample:
                with self.assertRaisesRegex(ValueError, 'differs from the frozen corpus'):
                    await evaluate(None, label='fixture', revision='a'*40,
                                   environment='protocol-fixture', dataset_path=alias)
                review.assert_not_called()
                sample.assert_not_awaited()

    async def test_exposed_dataset_does_not_require_heldout_review(self):
        with patch('rehearsal.quality_decision.require_review', side_effect=ValueError('Review pending')) as review, \
             patch('rehearsal.evaluate.sample', new_callable=AsyncMock,
                   side_effect=lambda _client, case, **kwargs: (case[0],'completed',0,0,False)) as sample:
            await evaluate(None, label='fixture', revision='a'*40,
                           environment='protocol-fixture', dataset_path=DATASET)
            review.assert_not_called()
            self.assertGreater(sample.await_count, 0)

    async def test_copied_fixture_requires_the_exact_reviewed_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            canonical, alias = (Path(directory)/name for name in ('heldout.json','copy.json'))
            payload = json.loads(DATASET.read_bytes())
            payload['dataset'] = 'synthetic-test-heldout'
            raw = json.dumps(payload).encode()
            canonical.write_bytes(raw)
            alias.write_bytes(raw)
            digest = sha256(raw).hexdigest()
            for approved_digest in ('0'*64, digest):
                with self.subTest(exact_review=approved_digest == digest), \
                     patch.dict(DATASETS, {'bilingual-heldout-v2':canonical}), \
                     patch('rehearsal.quality_decision.require_review',
                           return_value={'dataset_sha256':approved_digest}), \
                     patch('rehearsal.evaluate.sample', new_callable=AsyncMock,
                           side_effect=lambda _client, case, **kwargs: (case[0],'completed',0,0,False)) as sample:
                    if approved_digest != digest:
                        with self.assertRaisesRegex(ValueError, 'evaluated corpus bytes'):
                            await evaluate(None, label='fixture', revision='a'*40,
                                           environment='protocol-fixture', dataset_path=alias)
                        sample.assert_not_awaited()
                    else:
                        report = await evaluate(None, label='fixture', revision='a'*40,
                                                environment='protocol-fixture', dataset_path=alias)
                        self.assertEqual(report['dataset_sha256'], digest)
                        self.assertEqual(sample.await_count, len(payload['cases']))
