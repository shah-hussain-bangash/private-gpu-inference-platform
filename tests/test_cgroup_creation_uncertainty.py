"""Ordinary temp files simulate cgroup creation uncertainty; no child/kernel scope is created."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from rehearsal import cgroup_workload as scope


class CreationUncertaintyTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        cgroot=self.root/'fake-cgroups'
        parent=cgroot/'delegated';parent.mkdir(parents=True)
        (parent/'cgroup.subtree_control').write_text('memory pids')
        with patch.object(scope,'CGROUP_ROOT',cgroot.resolve()),\
             patch.object(scope.sys,'platform','linux'),\
             patch.object(scope,'windows_storage_required',return_value=False):
            self.owner=scope.OwnedCgroupWorkload(parent,self.root/'fixed.claim',self.root/'events.jsonl')
        self.addCleanup(self.close_files)

    def close_files(self):
        for stream in (self.owner.claim,self.owner.journal,self.owner.log):
            if stream is not None and not stream.closed:
                stream.close()

    def prepare(self):
        self.owner.prepare([sys.executable,'-I','-S','-c','pass'],memory_bytes=64*1024**2,pids=2)

    def uncertain_creation(self,error):
        original=Path.mkdir
        def mkdir(path,*args,**kwargs):
            result=original(path,*args,**kwargs)
            if path==self.owner.group:
                raise error  # Inject failure after creation, before ownership can be recorded.
            return result
        with patch.object(Path,'mkdir',mkdir),patch.object(self.owner,'_spawn_paused') as spawn:
            with self.assertRaises(type(error)) as raised:
                self.prepare()
            self.assertIs(raised.exception,error)
            spawn.assert_not_called()
        self.assertFalse(self.owner.group_owned)
        self.assertTrue(self.owner.group.exists())
        result=self.owner.abort(.1)
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['scope_empty'])
        self.assertTrue(self.owner.claim_path.exists())
        self.assertTrue(self.owner.group.exists())
        self.assertFalse((self.owner.group/'cgroup.kill').exists())
        self.assertEqual(result['failures']['scope_creation'],'UnconfirmedCreation')
        self.assertNotIn('PRIVATE',json.dumps(result))
        with self.assertRaises(RuntimeError):
            self.owner.release()

    def test_cancellation_after_mkdir_cannot_clear_claim_or_confirm_scope_cleanup(self):
        self.uncertain_creation(KeyboardInterrupt())

    def test_error_after_mkdir_cannot_clear_claim_or_confirm_scope_cleanup(self):
        self.uncertain_creation(OSError('PRIVATE'))

    def test_generic_creation_error_without_directory_still_retains_claim(self):
        original=Path.mkdir
        def mkdir(path,*args,**kwargs):
            if path==self.owner.group:
                raise OSError('PRIVATE')
            return original(path,*args,**kwargs)
        with patch.object(Path,'mkdir',mkdir),patch.object(self.owner,'_spawn_paused') as spawn:
            with self.assertRaises(OSError):
                self.prepare()
            spawn.assert_not_called()
        result=self.owner.abort(.1)
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['scope_empty'])
        self.assertFalse(self.owner.group.exists())
        self.assertTrue(self.owner.claim_path.exists())

    def test_exclusive_creation_refusal_never_adopts_or_removes_existing_directory(self):
        self.owner.group.mkdir()
        marker=self.owner.group/'keep';marker.write_text('existing')
        with patch.object(self.owner,'_spawn_paused') as spawn:
            with self.assertRaises(FileExistsError):
                self.prepare()
            spawn.assert_not_called()
        self.assertFalse(self.owner.group_owned)
        self.assertFalse(self.owner.group_creation_uncertain)
        self.assertEqual(self.owner.abort(.1)['status'],'confirmed')
        self.assertEqual(marker.read_text(),'existing')
        self.assertFalse((self.owner.group/'cgroup.kill').exists())
        self.assertFalse(self.owner.claim_path.exists())

    def fake_kernel_mkdir(self):
        original=Path.mkdir
        def mkdir(path,*args,**kwargs):
            result=original(path,*args,**kwargs)
            if path==self.owner.group:
                (path/'cgroup.events').write_text('populated 0\n')
                (path/'cgroup.kill').write_text('')
            return result
        return mkdir

    def abort_fake_owned_scope(self):
        original=Path.rmdir
        def rmdir(path):
            if path==self.owner.group:
                self.assertTrue(path.resolve().is_relative_to(self.root.resolve()))
                for child in path.iterdir():
                    self.assertTrue(child.is_file())
                    child.unlink()  # Remove only newly owned ordinary fixture interfaces.
            return original(path)
        with patch.object(Path,'rmdir',rmdir):
            return self.owner.abort(.1)

    def test_normal_owned_creation_still_cleans_confirmed_scope_and_claim(self):
        with patch.object(Path,'mkdir',self.fake_kernel_mkdir()),patch.object(self.owner,'_spawn_paused'):
            self.prepare()
        self.assertTrue(self.owner.group_owned)
        self.assertFalse(self.owner.group_creation_uncertain)
        self.assertEqual(self.abort_fake_owned_scope()['status'],'confirmed')
        self.assertFalse(self.owner.group.exists())
        self.assertFalse(self.owner.claim_path.exists())

    def test_limit_write_failure_after_confirmed_creation_remains_cleanable(self):
        original=Path.write_text
        def write(path,text,*args,**kwargs):
            if path==self.owner.group/'memory.max':
                raise OSError('PRIVATE')
            return original(path,text,*args,**kwargs)
        with patch.object(Path,'mkdir',self.fake_kernel_mkdir()),patch.object(Path,'write_text',write),\
             patch.object(self.owner,'_spawn_paused') as spawn:
            with self.assertRaises(OSError):
                self.prepare()
            spawn.assert_not_called()
        self.assertTrue(self.owner.group_owned)
        self.assertFalse(self.owner.group_creation_uncertain)
        self.assertEqual(self.abort_fake_owned_scope()['status'],'confirmed')
        self.assertFalse(self.owner.group.exists())
        self.assertFalse(self.owner.claim_path.exists())


if __name__=='__main__':
    unittest.main()
