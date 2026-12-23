"""Policy and safety checks use protocol fixtures only; never call the held-out model."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from rehearsal.evaluate import DATASETS, PROMPT_VARIANTS, evaluate, load_dataset
from rehearsal.quality_decision import ROOT, compare_reports, decision, load_contract, require_review
from rehearsal.workstation_final import run as final_run
from rehearsal.workstation_runner import TrackedBackend, artifact_manifest
from rehearsal.workstation_serving import percentile, profile


class QualityContractTests(unittest.IsolatedAsyncioTestCase):
    async def fixture(self, variant, wrong=(), failed=()):
        path = DATASETS['bilingual-workstation-challenge-v1']
        _, _, cases = load_dataset(path)
        mapping = {PROMPT_VARIANTS[variant][c['category']] + c['prompt']: c for c in cases}
        def handler(request):
            case = mapping[json.loads(request.content)['messages'][0]['content']]
            if case['id'] in failed:
                return httpx.Response(503)
            answer = 'wrong' if case['id'] in wrong else case['expected']
            frames = ({'type': 'delta', 'delta': answer}, {'type': 'completed'})
            return httpx.Response(200, headers={'Content-Type':'text/event-stream'}, text=''.join('data: '+json.dumps(f)+'\n\n' for f in frames))
        async with httpx.AsyncClient(base_url='http://test', transport=httpx.MockTransport(handler)) as client:
            return await evaluate(client, label='FIXTURE-NOT-GPU', revision='a'*40,
                environment='gpu-model-synthetic', trace=True, dataset_path=path, prompt_variant=variant)

    def compare(self, baseline, candidate):
        policy, freeze = load_contract()
        return compare_reports(baseline, candidate,
            dataset_path=DATASETS['bilingual-workstation-challenge-v1'], criteria=policy['challenge'],
            revision='a'*40, baseline_variant='task-routed', candidate_variant=freeze['candidate'])

    async def test_challenge_counts_regressions_and_tampering(self):
        baseline = await self.fixture('task-routed', wrong=['fresh-inspection-en'])
        candidate = await self.fixture('bilingual-fewshot-v1')
        result = self.compare(baseline, candidate)
        self.assertTrue(result['passed'])
        self.assertEqual(result['recovered_cases'], ['fresh-inspection-en'])
        for condition in ('citation', 'abstention', 'extraction'):
            cases = load_dataset(DATASETS['bilingual-workstation-challenge-v1'])[2]
            key = next(c['id'] for c in cases if c['language']=='ar' and c['category']==condition)
            regressed = await self.fixture('bilingual-fewshot-v1', wrong=[key])
            self.assertFalse(self.compare(baseline, regressed)['passed'])
        corrupted = deepcopy(candidate)
        corrupted['by_language']['ar']['matched'] = 0
        with self.assertRaisesRegex(ValueError, 'summary'):
            self.compare(baseline, corrupted)
        corrupted = deepcopy(candidate)
        corrupted['prompt_rules_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'prompt'):
            self.compare(baseline, corrupted)
        incomplete = await self.fixture('bilingual-fewshot-v1', failed=[candidate['cases'][0]['id']])
        self.assertFalse(self.compare(baseline, incomplete)['passed'])
        self.assertFalse(self.compare(incomplete | {'prompt_variant': baseline['prompt_variant'], 'prompt_rules_sha256': baseline['prompt_rules_sha256']}, candidate)['passed'])

    async def test_pending_review_blocks_decision_and_all_inference(self):
        base, candidate = await self.fixture('task-routed'), await self.fixture('bilingual-fewshot-v1')
        result = decision({'git_revision':'a'*40, 'source_unchanged':True, 'runs':[base,candidate]})
        self.assertEqual(result['decision'], 'block')
        self.assertTrue(result['gates']['challenge']['passed'])
        self.assertEqual(result['gates']['heldout']['status'], 'pending-independent-review')
        for variant in ('bilingual-conflict-v2-dev', 'bilingual-fields-v3-dev', 'bilingual-fields-v4-dev'):
            development_only = await self.fixture(variant)
            rejected = decision({'git_revision':'a'*40, 'source_unchanged':True, 'runs':[base,development_only]})
            self.assertEqual(rejected['decision'], 'block')
            self.assertEqual(rejected['gates']['challenge']['status'], 'pending-measurement')
        with patch('rehearsal.workstation_final.OwnedVllm') as runtime:
            with self.assertRaisesRegex(ValueError, 'review'):
                await final_run(None)
            runtime.assert_not_called()
        client = AsyncMock()
        with self.assertRaisesRegex(ValueError, 'review'):
            await evaluate(client, label='blocked', revision='a'*40, environment='gpu-model-synthetic',
                dataset_path=DATASETS['bilingual-heldout-v2'])
        client.stream.assert_not_called()

    async def test_retained_outputs_are_rescored_without_relaxing_exact_match(self):
        base, candidate = await self.fixture('task-routed'), await self.fixture('bilingual-fewshot-v1')
        # Counts and booleans still claim a perfect result after this corruption.
        for output in ('unsupported answer', '', 42, None):
            corrupted = deepcopy(candidate)
            corrupted['cases'][0]['synthetic_observed_output'] = output
            with self.assertRaises(ValueError):
                self.compare(base, corrupted)
        missing = deepcopy(candidate)
        del missing['cases'][0]['synthetic_observed_output']
        with self.assertRaisesRegex(ValueError, 'retained synthetic output'):
            self.compare(base, missing)
        padded = deepcopy(candidate)
        padded['cases'][0]['synthetic_observed_output'] = ' \n' + padded['cases'][0]['synthetic_observed_output'] + '\n '
        self.assertTrue(self.compare(base, padded)['passed'])
        # An accurately recorded wrong answer remains a quality failure, not invalid evidence.
        wrong = await self.fixture('bilingual-fewshot-v1', wrong=[candidate['cases'][0]['id']])
        self.assertFalse(self.compare(base, wrong)['passed'])

    async def test_duplicate_runs_are_rejected_in_either_order(self):
        base, candidate = await self.fixture('task-routed'), await self.fixture('bilingual-fewshot-v1')
        failed = await self.fixture('bilingual-fewshot-v1', wrong=[candidate['cases'][0]['id']])
        for duplicates in ([failed, candidate], [candidate, failed], [candidate, candidate]):
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                decision({'git_revision':'a'*40, 'source_unchanged':True, 'runs':[base, *duplicates]})

    def test_invalid_decision_cli_reports_error_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'invalid.json'
            path.write_text('{')
            process = subprocess.run([sys.executable, '-m', 'rehearsal.quality_decision', str(path)],
                                     capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(process.returncode, 2)
        self.assertIn('Invalid workstation evidence', process.stderr)
        self.assertNotIn('Traceback', process.stderr)
        self.assertEqual(process.stdout, '')

    def test_exact_review_identity_and_freeze_integrity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(ROOT/'evaluation', root/'evaluation')
            review_path = root/'evaluation/heldout-review-v2.json'
            review = json.loads(review_path.read_bytes())
            with self.assertRaises(ValueError): require_review(root)
            review.update(status='approved', independent_reviewer='TEST FIXTURE REVIEWER',
                review_reference='test-only', reviewed_at='2026-12-07T10:00:00+00:00', reviewed_pair_count=30)
            review_path.write_text(json.dumps(review))
            self.assertEqual(require_review(root)['status'], 'approved')
            review['dataset_sha256']='0'*64
            review_path.write_text(json.dumps(review))
            with self.assertRaises(ValueError): require_review(root)
            policy_path=root/'evaluation/workstation-quality-policy-v1.json'
            policy_path.write_bytes(policy_path.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError, 'policy'): load_contract(root)

    def test_dataset_inventory_is_disjoint_and_balanced(self):
        _, _, fresh = load_dataset(DATASETS['bilingual-heldout-v2'])
        self.assertEqual(len(fresh),60)
        for key in ('bilingual-v1','bilingual-holdout-v1','bilingual-workstation-challenge-v1'):
            old=load_dataset(DATASETS[key])[2]
            self.assertTrue({x['prompt'] for x in old}.isdisjoint(x['prompt'] for x in fresh))
        for language in ('en','ar'):
            for category in ('citation','extraction','abstention'):
                self.assertEqual(sum(c['language']==language and c['category']==category for c in fresh),10)

    async def test_bounded_profile_measures_completion_separately_from_quality(self):
        cases=load_dataset(DATASETS['bilingual-workstation-challenge-v1'])[2]
        async def fake_sample(client, fixture, **kwargs):
            await asyncio.sleep(0)
            return fixture[0], 'completed', .01, .02, False
        with patch('rehearsal.workstation_serving.sample', side_effect=fake_sample):
            report=await profile(None,cases,'task-routed',2)
        self.assertEqual(report['outcomes'],{'completed':30})
        self.assertEqual(report['exact_matches'],0)
        self.assertEqual(report['completion_ms']['p95'],20)
        self.assertEqual(len(report['case_ids_in_send_order']),30)
        self.assertIsNone(percentile([], .95))

    async def test_context_budget_and_generation_observations(self):
        class Backend:
            ready=AsyncMock(return_value=True)
            count_prompt_tokens=AsyncMock(return_value=1009)
            async def __call__(self, request):
                yield 'answer'
        request=type('Request',(),dict(max_tokens=16,temperature=0,top_p=1,
            _usage={'completion_tokens':1},_finish_reason='stop'))()
        backend=TrackedBackend(Backend())
        with self.assertRaisesRegex(ValueError,'context'):
            _=[x async for x in backend(request)]
        self.assertTrue(await backend.ready())
        backend.backend.count_prompt_tokens.return_value=1008
        self.assertEqual([x async for x in backend(request)],['answer'])
        self.assertEqual(backend.observations[0]['finish_reason'],'stop')

    def test_development_successor_keeps_frozen_candidate_and_other_tasks_unchanged(self):
        policy, freeze = load_contract()
        self.assertEqual(freeze['candidate'], 'bilingual-fewshot-v1')
        before = PROMPT_VARIANTS[freeze['candidate']]
        after = PROMPT_VARIANTS['bilingual-conflict-v2-dev']
        self.assertEqual(before['citation'], after['citation'])
        self.assertEqual(before['extraction'], after['extraction'])
        self.assertNotEqual(before['abstention'], after['abstention'])
        self.assertIn('UNKNOWN', after['abstention'])
        self.assertTrue(policy['heldout']['independent_label_review_required'])
        with self.assertRaisesRegex(ValueError, 'review'):
            require_review()

    def test_field_successor_preserves_citation_abstention_and_frozen_contract(self):
        _, freeze = load_contract()
        self.assertEqual(freeze['candidate'], 'bilingual-fewshot-v1')
        before = PROMPT_VARIANTS['bilingual-conflict-v2-dev']
        for variant in ('bilingual-fields-v3-dev', 'bilingual-fields-v4-dev'):
            after = PROMPT_VARIANTS[variant]
            self.assertEqual(before['citation'], after['citation'])
            self.assertEqual(before['abstention'], after['abstention'])
            self.assertNotEqual(before['extraction'], after['extraction'])
        with self.assertRaisesRegex(ValueError, 'review'):
            require_review()

    def test_archived_gpu_evidence_replays_with_checked_in_dataset_bytes(self):
        suite = json.loads((ROOT/'evidence/quality-serving-recovery.json').read_bytes())
        digests = {load_dataset(DATASETS[key])[0]: load_dataset(DATASETS[key])[1]
                   for key in ('bilingual-v1', 'bilingual-holdout-v1', 'bilingual-workstation-challenge-v1')}
        for report in suite['runs']:
            self.assertEqual(report['dataset_sha256'], digests[report['dataset']])
        result = decision(suite)
        self.assertTrue(result['gates']['challenge']['passed'])
        self.assertEqual(result['decision'], 'block')
        self.assertEqual(result['gates']['heldout']['status'], 'pending-independent-review')

    def test_historical_cpu_replay_preserves_original_dataset_bytes_and_block(self):
        from rehearsal.release_gate import assess
        reports = json.loads((ROOT/'evidence/cpu-model-size-46929358288.json').read_bytes())['reports']
        report, = [item for item in reports if item['output_constraint']['mode'] == 'grammar']
        path = DATASETS['bilingual-holdout-cpu-replay-v1']
        self.assertEqual(load_dataset(path)[1], report['dataset_sha256'])
        self.assertEqual(load_dataset(path)[2], load_dataset(DATASETS['bilingual-holdout-v1'])[2])
        result = assess(report, dataset_path=path, revision=report['git_revision'], environment='cpu-model',
                        max_output_tokens=64, minima={'en':'0.55','ar':'0.55'}, category_minima={'extraction':'0.60'})
        self.assertEqual(result['decision'], 'block')
        self.assertTrue(result['by_category']['extraction']['en']['accuracy_threshold_met'])
        self.assertFalse(result['by_category']['extraction']['ar']['accuracy_threshold_met'])

    def test_model_manifest_requires_weights_and_hashes_files(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError): artifact_manifest(folder)
            Path(folder,'model.safetensors').write_bytes(b'test-only fake weights')
            Path(folder,'private.txt').write_text('excluded')
            manifest=artifact_manifest(folder)
            self.assertEqual(len(manifest),1)
            self.assertEqual(len(manifest[0]['sha256']),64)

