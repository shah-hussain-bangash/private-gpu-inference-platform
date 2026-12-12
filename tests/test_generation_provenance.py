"""Fabricated metadata fixtures only; no model responses or held-out inference."""

from copy import deepcopy
import json
import unittest
from unittest.mock import AsyncMock

from platform_local.gateway import GenerationRequest
from rehearsal.evaluate import load_dataset
from rehearsal.generation_provenance import generation_gate, observation_errors
from rehearsal.quality_decision import ROOT, decision, load_contract
from rehearsal.workstation_runner import TrackedBackend


class GenerationEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.policy,self.freeze = load_contract()
        self.suite = {'runs':[]}
        for name in ('challenge','heldout'):
            filename = 'bilingual-workstation-challenge-v1.json' if name == 'challenge' else 'bilingual-heldout-v2.json'
            dataset,_,cases = load_dataset(ROOT/'evaluation'/filename)
            for variant in (self.policy['comparison_baseline'],self.freeze['candidate']):
                rows = [dict(id=case['id'],language=case['language'],outcome='completed',generation=self.observation()) for case in cases]
                self.suite['runs'].append(dict(dataset=dataset,prompt_variant=variant,cases=rows))

    def observation(self):
        return dict(prompt_tokens=100,request_settings=dict(max_tokens=16,temperature=0,top_p=1,context_tokens=1024),
                    usage=dict(prompt_tokens=100,completion_tokens=3,total_tokens=103),finish_reason='stop')

    def check(self,suite=None):
        return generation_gate(self.suite if suite is None else suite,self.policy,self.freeze,ROOT)

    def test_complete_inventory_reports_stop_and_length_without_new_stop_only_threshold(self):
        row = next(row for row in self.suite['runs'][0]['cases'] if row['language'] == 'ar')
        row['generation']['finish_reason'] = 'length'
        result = self.check()
        self.assertTrue(result['passed'])
        self.assertEqual(len(result['profiles']),4)
        self.assertEqual(result['profiles'][0]['by_language']['ar']['valid_finish_reasons'],{'stop':8,'length':1})
        self.assertEqual(sum(group['valid_observations'] for profile in result['profiles'] for group in profile['by_language'].values()),156)

    def test_invalid_usage_settings_and_outcomes_are_counted_not_echoed(self):
        original = self.suite['runs'][0]['cases'][0]
        for mutate in (
            lambda row: row.pop('generation'),
            lambda row: row['generation'].update(usage=None),
            lambda row: row['generation'].update(request_settings=None),
            lambda row: row['generation'].update(prompt_tokens=True),
            lambda row: row['generation']['usage'].update(completion_tokens=3.0),
            lambda row: row['generation']['usage'].update(completion_tokens=-1),
            lambda row: row['generation']['usage'].update(total_tokens=104),
            lambda row: row['generation']['usage'].update(prompt_tokens=101,total_tokens=104),
            lambda row: row['generation']['usage'].update(completion_tokens=17,total_tokens=117),
            lambda row: row['generation'].update(prompt_tokens=1009,usage=dict(prompt_tokens=1009,completion_tokens=1,total_tokens=1010)),
            lambda row: row['generation']['request_settings'].update(max_tokens=17),
            lambda row: row['generation']['request_settings'].update(temperature=True),
            lambda row: row['generation']['request_settings'].update(temperature=float('nan')),
            lambda row: row['generation']['request_settings'].update(temperature=10**400),
            lambda row: row['generation']['request_settings'].update(top_p=.9),
            lambda row: row['generation'].update(finish_reason='PRIVATE unknown'),
            lambda row: row.update(outcome='client_timeout'),
        ):
            with self.subTest(mutate=mutate):
                suite = deepcopy(self.suite)
                row = suite['runs'][0]['cases'][0]
                mutate(row)
                result = self.check(suite)
                self.assertFalse(result['passed'])
                group = result['profiles'][0]['by_language'][original['language']]
                self.assertEqual(group['invalid_observations'],1)
                self.assertNotIn('PRIVATE',json.dumps(result,allow_nan=False))

    def test_missing_duplicate_or_mislabeled_inventory_cannot_pass(self):
        suites = []
        missing = deepcopy(self.suite)
        missing['runs'].pop()
        suites.append(missing)
        duplicate = deepcopy(self.suite)
        duplicate['runs'].append(deepcopy(duplicate['runs'][0]))
        suites.append(duplicate)
        for change in ('duplicate','unknown','language'):
            suite = deepcopy(self.suite)
            rows = suite['runs'][0]['cases']
            if change == 'duplicate':
                rows[1] = deepcopy(rows[0])
            elif change == 'unknown':
                rows[0]['id'] = 'PRIVATE unknown'
            else:
                rows[0]['language'] = 'PRIVATE unknown'
            suites.append(suite)
        for suite in suites:
            result = self.check(suite)
            self.assertFalse(result['passed'])
            self.assertNotIn('PRIVATE',json.dumps(result))

    def test_context_and_output_boundaries_accept_equivalent_numeric_sampling_settings(self):
        row = dict(outcome='completed',generation=self.observation())
        row['generation'].update(prompt_tokens=1008,finish_reason='length',
            usage=dict(prompt_tokens=1008,completion_tokens=16,total_tokens=1024))
        row['generation']['request_settings'].update(temperature=0.0,top_p=1.0)
        self.assertEqual(observation_errors(row,self.policy['settings']),[])
        row['generation']['usage']['completion_tokens'] = 17
        self.assertIn('output_budget',observation_errors(row,self.policy['settings']))

    def test_historical_phase_cannot_bypass_missing_observations_or_backfill_them(self):
        raw = (ROOT/'evidence/quality-serving-recovery.json').read_bytes()
        for phase in ('historical','final-paired-quality',None):
            suite = json.loads(raw)
            suite['phase'] = phase
            result = decision(suite)
            gate = result['gates']['generation_observations']
            self.assertFalse(gate['passed'])
            self.assertEqual(gate['missing_required_runs'],2)
            self.assertEqual(gate['ignored_other_runs'],4)
            self.assertEqual(result['decision'],'block')
            self.assertTrue(result['gates']['challenge']['passed'])
        self.assertEqual((ROOT/'evidence/quality-serving-recovery.json').read_bytes(),raw)

    def test_unknown_malformed_runs_are_ignored_without_echoing_or_authorizing(self):
        result = self.check({'runs':[None,{'dataset':['PRIVATE'],'prompt_variant':'x'}]})
        self.assertFalse(result['passed'])
        self.assertEqual(result['missing_required_runs'],4)
        self.assertNotIn('PRIVATE',json.dumps(result))


class TrackedMetadataTests(unittest.IsolatedAsyncioTestCase):
    async def test_capture_copies_usage_and_settings_without_extra_requests_or_prompt_text(self):
        class Backend:
            count_prompt_tokens = AsyncMock(return_value=100)
            async def __call__(self,request):
                request._usage = dict(prompt_tokens=100,completion_tokens=2,total_tokens=102)
                request._finish_reason = 'length'
                yield 'fixture'
        request = GenerationRequest(model='local-test',messages=[{'role':'user','content':'PRIVATE prompt'}],
                                    max_tokens=16,temperature=0.0,top_p=1.0)
        backend = TrackedBackend(Backend())
        self.assertEqual([part async for part in backend(request)],['fixture'])
        backend.backend.count_prompt_tokens.assert_awaited_once_with(request)
        observed, = backend.observations
        request._usage['completion_tokens'] = 999
        request.temperature = 1
        self.assertEqual(observed['usage']['completion_tokens'],2)
        self.assertEqual(observed['request_settings']['temperature'],0)
        self.assertEqual(observed['request_settings']['context_tokens'],1024)
        self.assertEqual(observed['finish_reason'],'length')
        self.assertNotIn('PRIVATE',json.dumps(observed))
