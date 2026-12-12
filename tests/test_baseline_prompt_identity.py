"""Temporary archived metadata and in-memory prompt changes; no inference or genuine approval."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal.evaluate import PROMPT_VARIANTS
from rehearsal.quality_decision import (ROOT, baseline_prompt_gate, baseline_prompt_reference,
    decision, load_contract, require_baseline_prompt)
from rehearsal.workstation_final import run


class BaselinePromptTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.policy,self.freeze = load_contract()
        self.raw = (ROOT/'evidence/quality-serving-recovery.json').read_bytes()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/'evidence').mkdir()
        self.path = self.root/'evidence/quality-serving-recovery.json'
        self.path.write_bytes(self.raw)

    def test_unchanged_baseline_has_one_identity_and_capture_matches(self):
        reference = require_baseline_prompt(self.policy,self.root)
        self.assertEqual(reference['archived_runs'],3)
        self.assertEqual(reference['measurement_git_revision'],'8355e6889fd921fc8b55f594fbed9f34e282b1b4')
        self.assertEqual(reference['prompt_rules_sha256'],
            '0d90f2be2e35f4806b277280b37dff85116212d0864e1fe141033fbc9c690c36')
        self.assertTrue(baseline_prompt_gate({'baseline_prompt_reference':reference},self.policy,self.root)['passed'])

    async def test_changed_baseline_blocks_before_queries_checkpoint_or_runtime(self):
        baseline = self.policy['comparison_baseline']
        changed = {key:value+' PRIVATE changed rule' for key,value in PROMPT_VARIANTS[baseline].items()}
        reference = baseline_prompt_reference(self.policy,self.root)
        with patch.dict(PROMPT_VARIANTS,{baseline:changed}):
            # Existing candidate freeze alone does not detect a baseline-only change.
            self.assertEqual(load_contract()[1]['candidate'],self.freeze['candidate'])
            self.assertFalse(baseline_prompt_gate({'baseline_prompt_reference':reference},self.policy,self.root)['passed'])
            with self.assertRaisesRegex(ValueError,'Baseline prompt differs'):
                require_baseline_prompt(self.policy,self.root)
            with patch('rehearsal.workstation_final.require_review',return_value={'status':'SYNTHETIC TEST ONLY'}), \
                 patch('rehearsal.workstation_final.subprocess.check_output') as source, \
                 patch('rehearsal.workstation_final.write_report') as output, \
                 patch('rehearsal.workstation_final.OwnedVllm') as runtime:
                with self.assertRaises(ValueError) as error:
                    await run(None)
            self.assertNotIn('PRIVATE',str(error.exception))
            source.assert_not_called()
            output.assert_not_called()
            runtime.assert_not_called()

    def test_missing_changed_or_wrongly_typed_capture_cannot_pass(self):
        reference = require_baseline_prompt(self.policy,self.root)
        for captured in (None,reference|{'reference_sha256':'0'*64},reference|{'archived_runs':3.0},
                         reference|{'measurement_git_revision':'b'*40},reference|{'extra':float('nan')}):
            gate = baseline_prompt_gate({'baseline_prompt_reference':captured},self.policy,self.root)
            self.assertFalse(gate['passed'])
            json.dumps(gate,allow_nan=False)

    def test_missing_ambiguous_or_malformed_archived_hash_is_refused(self):
        for mode in ('missing','ambiguous','malformed','no-runs'):
            data = json.loads(self.raw)
            baseline = [row for row in data['runs'] if row['prompt_variant'] == self.policy['comparison_baseline']]
            if mode == 'missing':
                data['runs'] = []
            elif mode == 'no-runs':
                data.pop('runs')
            else:
                baseline[0]['prompt_rules_sha256'] = '0'*64 if mode == 'ambiguous' else 'PRIVATE invalid'
            self.path.write_text(json.dumps(data),encoding='utf-8')
            with self.assertRaises(ValueError) as error:
                require_baseline_prompt(self.policy,self.root)
            self.assertNotIn('PRIVATE',str(error.exception))
        self.path.unlink()
        with self.assertRaises(ValueError):
            require_baseline_prompt(self.policy,self.root)

    def test_archive_byte_drift_invalidates_old_capture_even_with_same_prompt(self):
        reference = require_baseline_prompt(self.policy,self.root)
        self.path.write_bytes(self.raw+b'\n')
        gate = baseline_prompt_gate({'baseline_prompt_reference':deepcopy(reference)},self.policy,self.root)
        self.assertTrue(gate['current_prompt_matches_archive'])
        self.assertFalse(gate['captured_reference_matches'])
        self.assertFalse(gate['passed'])

    def test_historical_phase_cannot_bypass_missing_reference_or_backfill_archive(self):
        for phase in ('historical','final-paired-quality',None):
            suite = json.loads(self.raw)
            suite['phase'] = phase
            result = decision(suite)
            gate = result['gates']['baseline_prompt_identity']
            self.assertTrue(gate['current_prompt_matches_archive'])
            self.assertFalse(gate['captured_reference_matches'])
            self.assertFalse(gate['passed'])
            self.assertEqual(result['decision'],'block')
            self.assertTrue(result['gates']['challenge']['passed'])
        self.assertEqual((ROOT/'evidence/quality-serving-recovery.json').read_bytes(),self.raw)
