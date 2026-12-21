"""Simulated owned handles and cgroup files; no process or kernel scope is created."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from rehearsal import cgroup_workload as scope


class AbortCancellationTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        cgroot=self.root/'fake-cgroups'
        parent=cgroot/'delegated'
        parent.mkdir(parents=True)
        with patch.object(scope,'CGROUP_ROOT',cgroot.resolve()),\
             patch.object(scope.sys,'platform','linux'),\
             patch.object(scope,'windows_storage_required',return_value=False):
            self.owner=scope.OwnedCgroupWorkload(parent,self.root/'fixed.claim',self.root/'events.jsonl')
        self.owner.claim=self.owner.claim_path.open('xb')
        self.owner.claim.write(self.owner.run_id.encode());self.owner.claim.flush()
        self.owner.journal=self.owner.journal_path.open('xb')
        self.owner.state='claimed'
        self.owner.group.mkdir();self.owner.group_owned=True
        (self.owner.group/'cgroup.kill').write_text('')
        (self.owner.group/'cgroup.events').write_text('populated 0\n')
        self.owner.process=Mock(stdin=BytesIO())
        self.owner.process.poll.return_value=None
        self.owner.process.wait.return_value=0
        self.addCleanup(self.close_files)

    def close_files(self):
        for stream in (self.owner.claim,self.owner.journal,self.owner.log,self.owner.process.stdin):
            if stream is not None and not stream.closed:
                stream.close()

    def assert_retained_and_unlocked(self):
        self.assertTrue(self.owner.claim_path.exists())
        self.assertTrue(self.owner.group_owned)
        acquired=self.owner._lock.acquire(blocking=False)
        if acquired:
            self.owner._lock.release()
        self.assertTrue(acquired)
        with self.assertRaises(RuntimeError):
            self.owner.release()

    def assert_scope_kill_attempted(self):
        self.assertEqual((self.owner.group/'cgroup.kill').read_text(),'1')

    def test_wait_cancellation_still_attempts_scope_cleanup_then_reraises_same_interrupt(self):
        error=KeyboardInterrupt()
        self.owner.process.wait.side_effect=error
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.owner.abort(.1)
        self.assertIs(raised.exception,error)
        self.assert_scope_kill_attempted()
        self.assert_retained_and_unlocked()
        rows=[json.loads(line) for line in self.owner.journal_path.read_text().splitlines()]
        self.assertEqual(rows[-1]['event'],'cleanup-unconfirmed')
        self.assertFalse(rows[-1]['child_wait'])
        self.assertTrue(rows[-1]['scope_empty'])
        self.assertEqual(rows[-1]['failures']['child'],'KeyboardInterrupt')

    def test_termination_system_exit_still_attempts_scope_cleanup_and_retains_claim(self):
        error=SystemExit('PRIVATE')
        self.owner.process.terminate.side_effect=error
        with self.assertRaises(SystemExit) as raised:
            self.owner.abort(.1)
        self.assertIs(raised.exception,error)
        self.assert_scope_kill_attempted()
        self.assert_retained_and_unlocked()
        self.assertNotIn('PRIVATE',self.owner.journal_path.read_text())

    def test_later_journal_cancellation_does_not_replace_original_interrupt(self):
        first=KeyboardInterrupt()
        self.owner.process.wait.side_effect=first
        with patch.object(self.owner,'_emit',side_effect=SystemExit('PRIVATE')):
            with self.assertRaises(KeyboardInterrupt) as raised:
                self.owner.abort(.1)
        self.assertIs(raised.exception,first)
        self.assert_scope_kill_attempted()
        self.assert_retained_and_unlocked()
        self.assertEqual(self.owner.journal_path.read_text(),'')

    def test_scope_kill_cancellation_is_recorded_without_claiming_empty_scope(self):
        error=KeyboardInterrupt()
        attempts=[]
        original=Path.write_text
        def write(path,text,*args,**kwargs):
            if path==self.owner.group/'cgroup.kill':
                attempts.append(text)
                raise error
            return original(path,text,*args,**kwargs)
        with patch.object(Path,'write_text',write):
            with self.assertRaises(KeyboardInterrupt) as raised:
                self.owner.abort(.1)
        self.assertIs(raised.exception,error)
        self.assertEqual(attempts,['1'])
        self.owner.process.wait.assert_called_once()
        self.assert_retained_and_unlocked()
        rows=[json.loads(line) for line in self.owner.journal_path.read_text().splitlines()]
        self.assertEqual(rows[-1]['event'],'cleanup-unconfirmed')
        self.assertTrue(rows[-1]['child_wait'])
        self.assertFalse(rows[-1]['scope_empty'])
        self.assertEqual(rows[-1]['failures']['scope'],'KeyboardInterrupt')


if __name__=='__main__':
    unittest.main()
