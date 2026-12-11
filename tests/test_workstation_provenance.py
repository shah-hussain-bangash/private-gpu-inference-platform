"""Synthetic provenance tests; never start a GPU worker or read held-out responses."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.quality_decision import ROOT, decision, load_contract
from rehearsal.workstation_final import run
from rehearsal.workstation_provenance import (
    baseline_identity, final_provenance_gates, require_baseline_artifacts, require_baseline_runtime, runtime_snapshot,
)
from rehearsal.workstation_runner import artifact_manifest


class ProvenanceTests(unittest.TestCase):
    def suite(self):
        policy, _ = load_contract()
        reference = baseline_identity()
        runtime = {'python':'3.12.0', 'packages':{'vllm':reference['runtime']['vllm'], 'torch':'test', 'transformers':'test'},
                   'gpu_inventory':reference['runtime']['gpu_inventory']}
        return policy, {'settings':{**policy['settings'], 'seed':0, 'generation_config':'vllm', 'dtype':'float16'},
                        'baseline_artifact_reference':reference, 'model_files':reference['model_files'],
                        'model_files_after':deepcopy(reference['model_files']),
                        'runtime_before':runtime, 'runtime_after':deepcopy(runtime), 'execution_status':'completed',
                        'evaluation_status':'completed', 'finalization_status':'completed',
                        'finalization_failures':{}, 'report_stage':'final-attempt'}

    def test_changed_or_missing_model_and_tokenizer_files_block_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = root/'model'
            model.mkdir()
            (model/'model.safetensors').write_bytes(b'fixture weights, not a real model')
            (model/'tokenizer.json').write_text('{}')
            (root/'evidence').mkdir()
            (root/'evidence/quality-serving-recovery.json').write_text(json.dumps({
                'model_files':artifact_manifest(model), 'vllm_version':'fixture', 'hardware':'fixture GPU'}))
            self.assertEqual(require_baseline_artifacts(model, root)[0], artifact_manifest(model))
            (model/'tokenizer.json').write_text('{"changed":true}')
            with self.assertRaisesRegex(ValueError, 'differ'):
                require_baseline_artifacts(model, root)
            (model/'tokenizer.json').unlink()
            with self.assertRaisesRegex(ValueError, 'differ'):
                require_baseline_artifacts(model, root)

    def test_provenance_gates_require_original_artifacts_settings_and_stability(self):
        policy, suite = self.suite()
        self.assertTrue(all(row['passed'] for row in final_provenance_gates(suite, policy).values()))
        require_baseline_runtime(suite['runtime_before'], suite['baseline_artifact_reference'])
        changed_runtime = deepcopy(suite['runtime_before'])
        changed_runtime['packages']['vllm'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'differs'):
            require_baseline_runtime(changed_runtime, suite['baseline_artifact_reference'])
        for section, mutate in (
            ('baseline_artifacts', lambda s: s['model_files_after'][0].update(sha256='0'*64)),
            ('baseline_artifacts', lambda s: s['baseline_artifact_reference'].update(reference_sha256='0'*64)),
            ('inference_settings', lambda s: s['settings'].update(temperature=1)),
            ('inference_settings', lambda s: s['settings'].update(seed=True)),
            ('runtime_hardware_stability', lambda s: s['runtime_after']['packages'].update(vllm='different')),
            ('baseline_runtime_hardware', lambda s: s['runtime_before']['packages'].update(vllm='different')),
            ('runtime_hardware_stability', lambda s: s['runtime_before'].update(gpu_inventory='')),
            ('execution_completed', lambda s: s.update(execution_status='failed')),
        ):
            corrupted = deepcopy(suite)
            mutate(corrupted)
            self.assertFalse(final_provenance_gates(corrupted, policy)[section]['passed'])
        self.assertTrue(all(not row['passed'] for row in final_provenance_gates({}, policy).values()))

    def test_runtime_capture_uses_selected_environment_and_bounded_commands(self):
        metadata = {'python':'3.12.0', 'packages':{'vllm':'test', 'torch':'test', 'transformers':'test'}}
        with patch('rehearsal.workstation_provenance.subprocess.check_output', side_effect=[json.dumps(metadata), 'GPU, driver, 10240\n']) as command:
            result = runtime_snapshot('/test/venv/bin/vllm')
        self.assertEqual(command.call_args_list[0].args[0][0], str(Path('/test/venv/bin/python').absolute()))
        self.assertEqual(result['gpu_inventory'], 'GPU, driver, 10240')
        for call in command.call_args_list:
            self.assertEqual(call.kwargs['timeout'], 15)
        with patch('rehearsal.workstation_provenance.subprocess.check_output', side_effect=subprocess.TimeoutExpired('fixture', 15)):
            with self.assertRaises(subprocess.TimeoutExpired):
                runtime_snapshot('/test/vllm')

    def test_archived_replay_cannot_avoid_provenance_gates_by_changing_phase(self):
        suite = json.loads((ROOT/'evidence/quality-serving-recovery.json').read_bytes())
        for phase in ('final-paired-quality', 'historical', None):
            suite['phase'] = phase
            result = decision(suite)
            self.assertTrue(result['gates']['challenge']['passed'])
            self.assertFalse(result['gates']['baseline_artifacts']['passed'])
            self.assertFalse(result['gates']['runtime_hardware_stability']['passed'])
            self.assertEqual(result['decision'], 'block')


class StartupSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_artifact_mismatch_never_starts_model_and_retains_block(self):
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(vllm_executable='/fixture/vllm', model_dir='/fixture/model',
                                   work_dir=directory, output=Path(directory)/'report.json')
            runtime = SimpleNamespace(start=AsyncMock(), stop=AsyncMock())
            with patch('rehearsal.workstation_final.require_review', return_value={'status':'TEST FIXTURE ONLY'}), \
                 patch('rehearsal.workstation_final.subprocess.check_output', side_effect=['', 'a'*40]), \
                 patch('rehearsal.workstation_final.source_fingerprint', return_value='b'*64), \
                 patch('rehearsal.workstation_final.OwnedVllm', return_value=runtime), \
                 patch('rehearsal.workstation_final.require_baseline_artifacts', side_effect=ValueError('fixture artifact mismatch')):
                with self.assertRaisesRegex(ValueError, 'artifact mismatch'):
                    await run(args)
            runtime.start.assert_not_called()
            runtime.stop.assert_awaited_once()
            report = json.loads(args.output.read_bytes())
            self.assertEqual(report['execution_status'], 'failed')
            self.assertEqual(report['quality_decision']['decision'], 'block')
            self.assertEqual(report['runs'], [])
