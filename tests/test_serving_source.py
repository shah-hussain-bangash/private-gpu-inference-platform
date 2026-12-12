"""Disposable Git state and controlled startup refusal; no serving/GPU/recovery run."""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.local_acceptance import source_fingerprint
from rehearsal.workstation_serving import run


class ServingSourceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source,self.launch = self.root/'source',self.root/'unrelated'
        for directory in (self.source,self.launch):
            directory.mkdir()
            (directory/'synthetic.txt').write_bytes(b'intended source' if directory == self.source else b'unrelated source')
            subprocess.run(['git','init','-q',str(directory)],check=True)
            subprocess.run(['git','-C',str(directory),'add','.'],check=True)
            subprocess.run(['git','-C',str(directory),'-c','user.name=Fixture',
                '-c','user.email=fixture@example.invalid','commit','-qm','Synthetic fixture'],check=True)
        self.revision = subprocess.check_output(['git','-C',str(self.source),'rev-parse','HEAD'],text=True).strip()
        self.assertNotEqual(self.revision,
            subprocess.check_output(['git','-C',str(self.launch),'rev-parse','HEAD'],text=True).strip())
        self.fingerprint = source_fingerprint(self.source)
        self.output = self.root/'report.json'
        self.args = SimpleNamespace(vllm_executable='/fixture/vllm',model_dir='/fixture/model',
            work_dir='/fixture/work',output=self.output)
        self.runtime = SimpleNamespace(start=AsyncMock(),stop=AsyncMock())

    async def exercise(self, *, source_dirty=False, source_changes=False):
        if source_dirty:
            (self.source/'synthetic.txt').write_bytes(b'dirty actual source')
        else:
            (self.launch/'unrelated.txt').write_bytes(b'dirty unrelated checkout')
        async def startup():
            target = self.source/'synthetic.txt' if source_changes else self.launch/'unrelated.txt'
            target.write_bytes(b'changed during mocked startup')
            raise ValueError('Controlled fixture startup refusal')
        self.runtime.start.side_effect = startup
        previous = Path.cwd()
        real_query = subprocess.check_output
        def query(command, **kwargs):
            if command[0] == 'git':
                return real_query(command,**kwargs)
            return 'FIXTURE metadata; not a hardware/runtime observation'
        try:
            os.chdir(self.launch)
            with ExitStack() as stack:
                stack.enter_context(patch('rehearsal.workstation_serving.SOURCE_ROOT',self.source))
                queries = stack.enter_context(patch('rehearsal.workstation_serving.subprocess.check_output',side_effect=query))
                owned = stack.enter_context(patch('rehearsal.workstation_serving.OwnedVllm',return_value=self.runtime))
                artifact = stack.enter_context(patch('rehearsal.workstation_serving.artifact_manifest',return_value=[]))
                with self.assertRaises(ValueError):
                    await run(self.args)
            if source_dirty:
                self.assertFalse(self.output.exists())
                owned.assert_not_called()
                artifact.assert_not_called()
                self.runtime.start.assert_not_called()
                self.runtime.stop.assert_not_called()
                self.assertEqual(len(queries.call_args_list),1)
            else:
                report = json.loads(self.output.read_text(encoding='utf-8'))
                self.assertEqual(report['git_revision'],self.revision)
                self.assertEqual(report['source_sha256'],self.fingerprint)
                self.assertEqual(report['source_unchanged'],not source_changes)
                self.assertEqual(report['execution_status'],'failed')
                self.assertEqual(report['runs'],[])
                self.assertEqual(report['profiles'],[])
                self.assertEqual(report['recovery_trials'],[])
                self.runtime.start.assert_awaited_once()
                self.runtime.stop.assert_awaited_once()
                git_calls = [call for call in queries.call_args_list if call.args[0][0] == 'git']
                for call in git_calls:
                    self.assertEqual(call.kwargs['cwd'],self.source)
        finally:
            os.chdir(previous)

    async def test_dirty_launch_directory_cannot_supply_revision_fingerprint_or_clean_status(self):
        await self.exercise()

    async def test_clean_launch_directory_cannot_hide_dirty_source(self):
        await self.exercise(source_dirty=True)

    async def test_actual_source_change_is_detected_from_unrelated_launch_directory(self):
        await self.exercise(source_changes=True)
