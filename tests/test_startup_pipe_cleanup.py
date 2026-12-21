"""Simulated startup descriptors/process; ordinary temp files, no real pipe/child/cgroup."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from rehearsal import cgroup_workload as scope


class StartupPipeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        cgroot=self.root/'fake-cgroups'
        parent=cgroot/'delegated';parent.mkdir(parents=True)
        with patch.object(scope,'CGROUP_ROOT',cgroot.resolve()),\
             patch.object(scope.sys,'platform','linux'),\
             patch.object(scope,'windows_storage_required',return_value=False):
            self.owner=scope.OwnedCgroupWorkload(parent,self.root/'fixed.claim',self.root/'events.jsonl')
        self.owner.group.mkdir()
        (self.owner.group/'cgroup.procs').write_text('123')
        self.child=Mock(pid=123)
        self.factory=Mock(return_value=self.child)
        self.closed=[]
        self.close_errors={}
        self.addCleanup(self.close_files)

    def close_files(self):
        for stream in (self.owner.claim,self.owner.journal,self.owner.log):
            if stream is not None and not stream.closed:
                stream.close()

    def close(self,fd):
        self.closed.append(fd)
        if fd in self.close_errors:
            raise self.close_errors[fd]

    def spawn(self,receipt=None):
        with patch.object(scope.os,'pipe',return_value=(101,102)),\
             patch.object(scope.os,'close',side_effect=self.close),\
             patch.object(scope.subprocess,'Popen',self.factory),\
             patch.object(scope.select,'select',return_value=([101],[],[])),\
             patch.object(scope.os,'read',return_value=self.owner.run_id.encode() if receipt is None else receipt):
            self.owner._spawn_paused([sys.executable,'-I','-S','-c','pass'],.1)

    def test_close_failure_does_not_mask_factory_error_or_skip_other_descriptor(self):
        first=ValueError('PRIVATE')
        self.factory.side_effect=first
        self.close_errors[101]=OSError('PRIVATE')
        with self.assertRaises(Exception) as raised:
            self.spawn()
        self.assertIs(raised.exception,first)
        self.assertEqual(self.closed,[101,102])
        self.assertEqual(self.owner.pipe_close_errors,{'read':'OSError'})

    def test_failed_write_close_is_not_automatically_retried(self):
        first=OSError('PRIVATE')
        self.close_errors[102]=first
        with self.assertRaises(OSError) as raised:
            self.spawn()
        self.assertIs(raised.exception,first)
        self.assertEqual(self.closed,[102,101])
        self.assertEqual(self.owner.pipe_close_errors,{'write':'OSError'})

    def test_first_startup_cancellation_survives_later_close_cancellation(self):
        first=KeyboardInterrupt()
        self.factory.side_effect=first
        self.close_errors[101]=SystemExit('PRIVATE')
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.spawn()
        self.assertIs(raised.exception,first)
        self.assertEqual(self.closed,[101,102])
        self.assertEqual(self.owner.pipe_close_errors,{'read':'SystemExit'})

    def test_unrelated_outer_exception_cannot_hide_read_close_failure(self):
        first=OSError('PRIVATE')
        self.close_errors[101]=first
        try:
            raise ValueError('outer context')
        except ValueError:
            with self.assertRaises(OSError) as raised:
                self.spawn()
        self.assertIs(raised.exception,first)
        self.assertEqual(self.closed,[102,101])
        self.assertEqual(self.owner.pipe_close_errors,{'read':'OSError'})

    def test_normal_handshake_closes_each_parent_descriptor_once(self):
        self.spawn()
        self.assertEqual(self.closed,[102,101])
        self.assertEqual(self.owner.pipe_close_errors,{})
        self.assertFalse(self.owner.spawn_uncertain)
        self.assertIs(self.owner.process,self.child)

    def test_receipt_failure_survives_read_descriptor_close_failure(self):
        self.close_errors[101]=OSError('PRIVATE')
        with self.assertRaises(ValueError) as raised:
            self.spawn(receipt=b'')
        self.assertIn('receipt ended',str(raised.exception))
        self.assertEqual(self.closed,[102,101])
        self.assertEqual(self.owner.pipe_close_errors,{'read':'OSError'})

    def test_unconfirmed_descriptor_close_retains_claim_after_other_cleanup(self):
        self.owner.state='claimed'
        self.owner.claim=self.owner.claim_path.open('xb')
        self.owner.claim.write(self.owner.run_id.encode());self.owner.claim.flush()
        self.owner.journal=self.owner.journal_path.open('xb')
        self.owner.pipe_close_errors={'read':'OSError'}
        result=self.owner.abort(.1)
        self.assertEqual(result['status'],'unconfirmed')
        self.assertTrue(result['child_wait'] and result['scope_empty'])
        self.assertEqual(result['failures']['pipes'],'UnconfirmedClosure')
        self.assertEqual(result['pipe_close_errors'],{'read':'OSError'})
        self.assertTrue(self.owner.claim_path.exists())
        self.assertNotIn('PRIVATE',json.dumps(result))
        with self.assertRaises(RuntimeError):
            self.owner.release()


if __name__=='__main__':
    unittest.main()
