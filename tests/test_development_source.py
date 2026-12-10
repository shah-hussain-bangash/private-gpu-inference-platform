"""Disposable Git checkouts and mocked inference; no GPU or real label approval."""

from contextlib import ExitStack, redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.local_acceptance import source_fingerprint
from rehearsal.workstation_runner import development


class DevelopmentSourceTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, *, change_source):
        policy_bytes = (Path(__file__).resolve().parents[1]/'evaluation/workstation-quality-policy-v1.json').read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source, launch = base/'source',base/'unrelated'
            (source/'evaluation').mkdir(parents=True)
            (launch/'evaluation').mkdir(parents=True)
            (source/'evaluation/workstation-quality-policy-v1.json').write_bytes(policy_bytes)
            code = source/'runner-fixture.txt'
            code.write_bytes(b'original synthetic source')
            # A plausible relative path in the launch directory must never supply policy.
            (launch/'evaluation/workstation-quality-policy-v1.json').write_bytes(b'PRIVATE invalid decoy JSON')
            subprocess.run(['git','init','-q',str(source)],check=True)
            subprocess.run(['git','-C',str(source),'add','.'],check=True)
            subprocess.run(['git','-C',str(source),'-c','user.name=Fixture',
                '-c','user.email=fixture@example.invalid','commit','-qm','Synthetic source fixture'],check=True)
            expected_revision = subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
            expected_fingerprint = source_fingerprint(source)
            output = launch/'report.json'
            args = SimpleNamespace(variants=['task-routed'],datasets=['bilingual-workstation-challenge-v1'],
                vllm_executable='/fixture/vllm',model_dir='/fixture/model',work_dir='/fixture/work',output=output)
            runtime = SimpleNamespace(origin='http://127.0.0.1:1',start=AsyncMock(),stop=AsyncMock())

            async def evaluated(*_, **kwargs):
                self.assertEqual(kwargs['revision'],expected_revision)
                self.assertEqual(kwargs['prompt_variant'],'task-routed')
                if change_source:
                    code.write_bytes(b'changed synthetic source')
                return {'cases':[],'by_language':{}}

            previous = Path.cwd()
            try:
                os.chdir(launch)
                with ExitStack() as stack:
                    stack.enter_context(patch('rehearsal.workstation_runner.SOURCE_ROOT',source))
                    owned = stack.enter_context(patch('rehearsal.workstation_runner.OwnedVllm',return_value=runtime))
                    stack.enter_context(patch('rehearsal.workstation_runner.artifact_manifest',return_value=[]))
                    stack.enter_context(patch('rehearsal.workstation_runner.VllmBackend',return_value=object()))
                    stack.enter_context(patch('rehearsal.workstation_runner.create_app',return_value=object()))
                    evaluation = stack.enter_context(patch('rehearsal.workstation_runner.evaluate',side_effect=evaluated))
                    real_query = subprocess.check_output
                    def query(command, **kwargs):
                        if command[0] == 'git':
                            return real_query(command,**kwargs)
                        return 'FIXTURE GPU metadata; no hardware query'
                    stack.enter_context(patch('rehearsal.workstation_runner.subprocess.check_output',side_effect=query))
                    with redirect_stdout(io.StringIO()):
                        report = await development(args)
                self.assertEqual(report['git_revision'],expected_revision)
                self.assertEqual(report['policy_sha256'],sha256(policy_bytes).hexdigest())
                self.assertEqual(report['source_sha256'],expected_fingerprint)
                self.assertEqual(report['source_unchanged'],not change_source)
                self.assertEqual(report,json.loads(output.read_text(encoding='utf-8')))
                self.assertNotIn('PRIVATE',output.read_text(encoding='utf-8'))
                evaluation.assert_awaited_once()
                owned.assert_called_once()
                runtime.start.assert_awaited_once()
                runtime.stop.assert_awaited_once()
            finally:
                os.chdir(previous)

    async def test_unrelated_launch_directory_cannot_supply_policy_revision_or_source(self):
        await self.exercise(change_source=False)

    async def test_real_source_change_is_detected_despite_unrelated_launch_directory(self):
        await self.exercise(change_source=True)
