"""Temporary approval fixtures only; never approve repository labels or run a model."""

from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.evaluate import DATASETS, evaluate
from rehearsal.quality_decision import ROOT, decision, require_review, review_capture_gate
from rehearsal.workstation_final import run


class ReviewContractTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        shutil.copytree(ROOT/'evaluation',self.root/'evaluation')
        (self.root/'evidence').mkdir()
        shutil.copyfile(ROOT/'evidence/quality-serving-recovery.json',self.root/'evidence/quality-serving-recovery.json')
        self.path = self.root/'evaluation/heldout-review-v2.json'
        self.review = json.loads(self.path.read_bytes()) | dict(status='approved',reviewed_pair_count=30,
            independent_reviewer='SYNTHETIC TEST REVIEWER',review_reference='fixture-only',reviewed_at='2026-12-07T10:00:00+00:00')
        self.limit = datetime(2026,12,8,tzinfo=timezone.utc)
        self.save(self.review)

    def save(self,review):
        self.path.write_text(json.dumps(review),encoding='utf-8')

    def test_valid_temporary_manifest_and_captured_review_match(self):
        self.assertEqual(require_review(self.root,not_after=self.limit),self.review)
        suite = dict(label_review=self.review,started_at='2026-12-07T11:00:00+00:00')
        self.assertTrue(review_capture_gate(suite,self.root)['passed'])
        # No measured runs exist, so a matching review cannot approve a release.
        result = decision(dict(suite,git_revision='a'*40,source_unchanged=True,runs=[]),self.root)
        self.assertTrue(result['gates']['label_review_capture']['passed'])
        self.assertEqual(result['decision'],'block')

    def test_typed_counts_schema_and_nonblank_identity_are_required(self):
        for change in (dict(schema_version=True),dict(schema_version=2),dict(reviewed_pair_count=30.0),
                dict(reviewed_pair_count=True),dict(required_pair_count=30.0),dict(required_pair_count=29),
                dict(independent_reviewer=True),dict(independent_reviewer='  '),dict(review_reference=['fixture']),
                dict(review_reference='\n '),dict(dataset_sha256='0'*64),dict(extra=float('nan'))):
            with self.subTest(change=change):
                self.save(self.review|change)
                with self.assertRaises(ValueError):
                    require_review(self.root,not_after=self.limit)

    def test_review_timestamp_must_be_aware_and_in_corpus_window(self):
        for timestamp in (True,'PRIVATE invalid timestamp','2026-12-07T10:00:00',
                          '2026-12-06T10:00:00+00:00','2026-12-09T10:00:00+00:00'):
            with self.subTest(timestamp=timestamp):
                self.save(self.review|dict(reviewed_at=timestamp))
                with self.assertRaises(ValueError) as error:
                    require_review(self.root,not_after=self.limit)
                self.assertNotIn('PRIVATE',str(error.exception))

    def test_missing_changed_or_post_start_review_capture_blocks(self):
        suite = dict(label_review=deepcopy(self.review),started_at='2026-12-07T11:00:00+00:00')
        for change in (dict(label_review=None),dict(label_review=self.review|dict(review_reference='different')),
                       dict(label_review=self.review|dict(reviewed_pair_count=30.0)),
                       dict(started_at=None),dict(started_at='2026-12-07T09:00:00+00:00')):
            with self.subTest(change=change):
                self.assertFalse(review_capture_gate(suite|change,self.root)['passed'])
        self.save(self.review|dict(status='pending'))
        self.assertFalse(review_capture_gate(suite,self.root)['passed'])

    async def test_invalid_review_never_reaches_source_queries_or_model_startup(self):
        self.save(self.review|dict(review_reference=True))
        with patch('rehearsal.workstation_final.require_review',side_effect=lambda:require_review(self.root,not_after=self.limit)), \
             patch('rehearsal.workstation_final.OwnedVllm') as runtime, \
             patch('rehearsal.workstation_final.subprocess.check_output') as source:
            with self.assertRaises(ValueError):
                await run(None)
        source.assert_not_called()
        runtime.assert_not_called()

    async def test_invalid_review_blocks_direct_evaluator_before_requests(self):
        self.save(self.review|dict(reviewed_at='PRIVATE invalid'))
        client = AsyncMock()
        with patch('rehearsal.quality_decision.require_review',side_effect=lambda:require_review(self.root,not_after=self.limit)):
            with self.assertRaises(ValueError):
                await evaluate(client,label='blocked',revision='a'*40,environment='gpu-model-synthetic',
                    dataset_path=DATASETS['bilingual-heldout-v2'])
        client.stream.assert_not_called()
