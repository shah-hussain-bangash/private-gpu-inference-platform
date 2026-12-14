"""Native bounded CPU scenario versus simulated helper/kernel observations."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from rehearsal.cpu_fixture import command
from rehearsal.workload_helper import CpuSession
from rehearsal.cgroup_workload import OwnedCgroupWorkload


RUN='a'*32
# Isolated subprocess is the subreaper, not the test runner or any existing service.
# It creates only the fixed fixture tree and waits all of its new descendants.
REAPER='''import ctypes,json,os,subprocess
from rehearsal.cpu_fixture import command
libc=ctypes.CDLL(None,use_errno=True)
if libc.prctl(36,1,0,0,0)!=0: raise OSError(ctypes.get_errno())
parent=subprocess.Popen(command('cpu-descendant-v1',2,'a'*32),stdout=subprocess.PIPE,start_new_session=True)
try:
    receipt=json.loads(parent.stdout.readline(513))
    code=parent.wait(timeout=4)
    alive=os.waitpid(-1,os.WNOHANG)==(0,0)
    child,status=os.waitpid(-1,0)
finally:
    parent.wait(timeout=4)
    parent.stdout.close()
    while True:
        try: os.waitpid(-1,0)
        except ChildProcessError: break
empty=True
print(json.dumps(dict(receipt=receipt,parent_returncode=code,descendant_alive_after_parent_wait=alive,
                     descendant_returncode=os.waitstatus_to_exitcode(status),all_children_waited=empty)))
'''


class DescendantTests(unittest.TestCase):
    def test_closed_command_bounds_reject_model_arbitrary_tasks_and_invalid_limits(self):
        for task,duration,nonce in [('model',2,RUN),([],2,RUN),('cpu-descendant-v1',1,RUN),
                                    ('cpu-descendant-v1',True,RUN),('cpu-timer-v1',31,RUN),
                                    ('cpu-descendant-v1',2,'invalid')]:
            with self.subTest(task=task),self.assertRaises(ValueError):
                command(task,duration,nonce)
        self.assertIn('-I',command('cpu-descendant-v1',2,RUN))

    @unittest.skipUnless(sys.platform=='linux','Native CPU-only fork/session/reaper test requires Linux.')
    def test_native_child_changes_session_outlives_parent_and_is_waited(self):
        result=subprocess.run([sys.executable,'-E','-s','-c',REAPER],capture_output=True,timeout=8,check=True)
        value=json.loads(result.stdout)
        self.assertEqual(value['receipt'],dict(task='cpu-descendant-v1',scope_run_id=RUN,session_changed=True))
        self.assertEqual(value['parent_returncode'],0)
        self.assertTrue(value['descendant_alive_after_parent_wait'])
        self.assertEqual(value['descendant_returncode'],0)
        self.assertTrue(value['all_children_waited'])
        self.assertEqual(result.stderr,b'')

    def test_session_requires_bound_receipt_separate_from_population(self):
        with tempfile.TemporaryDirectory() as temp:
            log=Path(temp)/'worker.log'
            session=CpuSession(RUN);session.task='cpu-descendant-v1'
            owner=Mock(state='released',run_id=RUN,log_path=log)
            session.owner=owner;owner.process.poll.return_value=0;owner.process.returncode=0
            owner.populated.return_value=True
            for raw,ok in [(json.dumps(dict(task=session.task,scope_run_id=RUN,session_changed=True)),True),
                           (json.dumps(dict(task=session.task,scope_run_id='b'*32,session_changed=True)),False),
                           ('{"task":"cpu-descendant-v1","scope_run_id":"'+RUN+'","session_changed":1}',False),
                           ('x'*513,False),('null',False),('{"session_changed":true,"session_changed":true}',False)]:
                log.write_text(raw)
                value=session.dispatch(dict(schema_version=1,run_id=RUN,seq=session.seq+1,op='status'))
                self.assertEqual(value['ok'],ok)
                if ok:
                    self.assertTrue(value['scope_populated'] and value['descendant_session_confirmed'])
                self.assertNotIn(str(log),json.dumps(value))

    def test_owned_population_rejects_missing_duplicate_or_oversized_state(self):
        with tempfile.TemporaryDirectory() as temp:
            owner=object.__new__(OwnedCgroupWorkload)
            owner.group=Path(temp);owner.group_owned=True;owner.state='released'
            events=owner.group/'cgroup.events'
            for raw,expected in [('populated 1\nfrozen 0\n',True),('populated 0\n',False)]:
                events.write_text(raw);self.assertIs(owner.populated(),expected)
            for raw in ['populated 0\npopulated 1\n','frozen 0\n','populated 2\n','x'*4097]:
                events.write_text(raw)
                with self.assertRaises(ValueError):owner.populated()
            owner.group_owned=False
            with self.assertRaises(RuntimeError):owner.populated()
