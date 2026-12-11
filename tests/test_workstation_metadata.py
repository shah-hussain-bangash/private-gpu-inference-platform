"""Mocked runner deadlines and disposable CPU helpers; no GPU or held-out calls."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from rehearsal.workstation_metadata import capture_metadata
from rehearsal.workstation_runner import development
from rehearsal.workstation_serving import run as serving


class MetadataHelperTests(unittest.TestCase):
    def test_owned_cpu_query_returns_trimmed_output(self):
        self.assertEqual(capture_metadata([sys.executable, '-c', "print('  fixture metadata  ')"]),
                         'fixture metadata')

    def test_owned_cpu_query_timeout_terminates_the_direct_helper(self):
        command = [sys.executable, '-S', '-c',
                   'import os,time; print(os.getpid(),flush=True); time.sleep(30)']
        with self.assertRaises(subprocess.TimeoutExpired) as caught:
            capture_metadata(command, timeout_seconds=0.5)
        # subprocess.check_output kills/waits for its own direct child on timeout.
        # /proc absence is a Linux presence snapshot, not arbitrary-descendant proof.
        if sys.platform == 'linux':
            pid = int(caught.exception.stdout.strip())
            self.assertFalse(Path('/proc', str(pid)).exists())


class MetadataTimeoutRetentionTests(unittest.IsolatedAsyncioTestCase):
    async def test_deadlines_retain_failed_phase_before_model_construction(self):
        for kind, failed_phase in (('development', 'hardware-capture'),
                                   ('serving', 'hardware-capture'), ('serving', 'runtime-version')):
            with self.subTest(kind=kind, phase=failed_phase), tempfile.TemporaryDirectory() as directory:
                module = 'rehearsal.workstation_runner' if kind == 'development' else 'rehearsal.workstation_serving'
                args = SimpleNamespace(output=Path(directory)/'report.json', work_dir=directory,
                    vllm_executable='/fixture/vllm', model_dir='/fixture/model',
                    variants=['task-routed'], datasets=['bilingual-v1'])
                metadata_calls = []

                def query(command, **kwargs):
                    if command[0] == 'git':
                        return '' if command[1] == 'status' else 'a'*40
                    self.assertEqual(kwargs.get('timeout'), 15, 'Metadata query has no required deadline')
                    self.assertEqual(kwargs.get('stderr'), subprocess.DEVNULL)
                    metadata_calls.append(command)
                    if failed_phase == 'runtime-version' and len(metadata_calls) == 1:
                        return 'FIXTURE GPU'
                    raise subprocess.TimeoutExpired(command, 15, output='PRIVATE output', stderr='PRIVATE error')

                with patch(module+'.subprocess.check_output', side_effect=query), \
                     patch(module+'.source_fingerprint', return_value='b'*64), \
                     patch(module+'.OwnedVllm') as runtime:
                    with self.assertRaises(subprocess.TimeoutExpired):
                        await (development(args) if kind == 'development' else serving(args))
                runtime.assert_not_called()
                raw = args.output.read_text(encoding='utf-8')
                report = json.loads(raw)
                self.assertEqual(report['failure'], {'type':'TimeoutExpired', 'step':failed_phase})
                self.assertEqual(report['execution_status'], 'failed')
                self.assertEqual(report['runs'], [])
                if kind == 'serving':
                    self.assertEqual(report['profiles'], [])
                    self.assertEqual(report['recovery_trials'], [])
                self.assertNotIn('PRIVATE', raw)


if __name__ == '__main__':
    unittest.main()
