"""Simulated cgroup files/owned handles; native bootstrap test is CPU-only, not containment."""

from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from rehearsal import cgroup_workload as scope


@unittest.skipUnless(sys.platform=='linux','Linux containment primitive.')
class ScopeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.cgroot = self.root/'cgroups'
        self.parent = self.cgroot/'delegated'
        self.parent.mkdir(parents=True)
        (self.parent/'cgroup.subtree_control').write_text('memory pids')
        for target,value in [('CGROUP_ROOT',self.cgroot),('windows_storage_required',lambda:False)]:
            patcher = patch.object(scope,target,value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.owner = self.owner_for()
        self.addCleanup(self.close_files)

    def owner_for(self):
        return scope.OwnedCgroupWorkload(self.parent,self.root/'claim',self.root/'journal')

    def close_files(self):
        for stream in (self.owner.claim,self.owner.journal,self.owner.log):
            if stream and not stream.closed:
                stream.close()

    def make_group(self,*args):
        self.owner.group.mkdir()
        self.owner.group_owned = True
        for name,value in [('cgroup.procs','123'),('cgroup.kill',''),('cgroup.events','populated 0\nfrozen 0\n')]:
            (self.owner.group/name).write_text(value)

    def spawn(self,*args):
        self.owner.process = Mock(pid=123,stdin=BytesIO())
        self.owner.process.poll.return_value = None
        self.owner.process.wait.return_value = 0

    def prepare(self):
        with patch.object(self.owner,'_make_group',side_effect=self.make_group),patch.object(self.owner,'_spawn_paused',side_effect=self.spawn):
            self.owner.prepare(['/approved/model-runtime','serve'],memory_bytes=1024**3,pids=16)

    def removable_group(self):
        # Normal files simulate kernel interfaces; remove only these fake files before rmdir.
        for child in self.owner.group.iterdir():
            child.unlink()

    def abort_success(self):
        real_rmdir = Path.rmdir
        def remove(path):
            if path==self.owner.group:
                self.removable_group()
            return real_rmdir(path)
        with patch.object(Path,'rmdir',remove):
            return self.owner.abort(.1)

    def test_absent_delegation_refuses_before_claim_or_spawn(self):
        (self.parent/'cgroup.subtree_control').write_text('pids')
        with patch.object(self.owner,'_spawn_paused') as spawn,self.assertRaises(ValueError):
            self.owner.prepare(['/runtime'],memory_bytes=1024**3,pids=16)
        spawn.assert_not_called()
        self.assertFalse((self.root/'claim').exists())

    def test_preexisting_claim_is_never_adopted_or_overwritten(self):
        (self.root/'claim').write_text('older uncertain attempt')
        with patch.object(self.owner,'_spawn_paused') as spawn,self.assertRaises(FileExistsError):
            self.owner.prepare(['/runtime'],memory_bytes=1024**3,pids=16)
        spawn.assert_not_called()
        self.assertEqual((self.root/'claim').read_text(),'older uncertain attempt')

    def test_paused_release_requires_durable_event_and_is_one_shot(self):
        self.prepare()
        child = self.owner.process
        original = self.owner._emit
        with patch.object(self.owner,'_emit',side_effect=OSError('PRIVATE')):
            with self.assertRaises(OSError):
                self.owner.release()
        self.assertEqual(child.stdin.getvalue(),b'')
        self.assertEqual(self.owner.state,'paused')
        with patch.object(self.owner,'_emit',wraps=original) as emit:
            self.owner.release()
            self.assertEqual(emit.call_args.args[0],'workload-release-requested')
        self.assertEqual(self.owner.state,'released')
        with self.assertRaises(RuntimeError):
            self.owner.release()

    def test_wait_and_empty_scope_required_before_claim_removal(self):
        self.prepare()
        child = self.owner.process
        child.poll.return_value = 0
        result = self.abort_success()
        child.wait.assert_called_once()
        child.terminate.assert_not_called()
        self.assertEqual(result['status'],'confirmed')
        self.assertFalse((self.root/'claim').exists())
        rows=[json.loads(line) for line in (self.root/'journal').read_text().splitlines()]
        self.assertEqual(rows[-1]['event'],'cleanup-confirmed')
        self.assertTrue(rows[-1]['child_wait'] and rows[-1]['scope_empty'])
        with self.assertRaises(RuntimeError):
            self.owner.prepare(['/runtime'],memory_bytes=1024**3,pids=16)

    def test_surviving_descendants_keep_claim_after_direct_child_wait(self):
        self.prepare()
        (self.owner.group/'cgroup.events').write_text('populated 1\nfrozen 0\n')
        self.owner.process.poll.return_value = 0
        result=self.owner.abort(.1)
        self.assertEqual(result['status'],'unconfirmed')
        self.assertTrue(result['child_wait'])
        self.assertFalse(result['scope_empty'])
        self.assertTrue((self.root/'claim').exists())
        self.assertEqual((self.owner.group/'cgroup.kill').read_text(),'1')
        with self.assertRaises(FileExistsError):
            self.owner_for().prepare(['/runtime'],memory_bytes=1024**3,pids=16)
        self.assertNotIn('PRIVATE',str(result))

    def test_wait_failure_keeps_claim_even_if_scope_empty(self):
        self.prepare()
        self.owner.process.wait.side_effect = OSError('PRIVATE PATH')
        result=self.owner.abort(.1)
        self.assertEqual(result['status'],'unconfirmed')
        self.assertTrue(result['scope_empty'])
        self.assertFalse(result['child_wait'])
        self.assertTrue((self.root/'claim').exists())
        self.assertNotIn('PRIVATE',str(result))

    def test_timeout_escalates_only_retained_direct_handle_then_waits(self):
        self.prepare()
        child=self.owner.process
        child.wait.side_effect=[subprocess.TimeoutExpired('owned',.1),0]
        self.assertEqual(self.abort_success()['status'],'confirmed')
        child.terminate.assert_called_once()
        child.kill.assert_called_once()
        self.assertEqual(child.wait.call_count,2)

    def test_spawn_exception_without_handle_keeps_uncertain_claim(self):
        def uncertain(*args):
            self.owner.spawn_uncertain=True
            raise OSError('PRIVATE')
        with patch.object(self.owner,'_make_group',side_effect=self.make_group),patch.object(self.owner,'_spawn_paused',side_effect=uncertain),self.assertRaises(OSError):
            self.owner.prepare(['/runtime'],memory_bytes=1024**3,pids=16)
        result=self.owner.abort(.1)
        self.assertEqual(result['status'],'unconfirmed')
        self.assertEqual(result['failures']['spawn'],'UnconfirmedCreation')
        self.assertTrue((self.root/'claim').exists())

    def test_keyboard_cancellation_retains_claim_and_owned_handle(self):
        def interrupted(*args):
            self.spawn()
            raise KeyboardInterrupt()
        with patch.object(self.owner,'_make_group',side_effect=self.make_group),patch.object(self.owner,'_spawn_paused',side_effect=interrupted),self.assertRaises(KeyboardInterrupt):
            self.owner.prepare(['/runtime'],memory_bytes=1024**3,pids=16)
        self.assertIsNotNone(self.owner.process)
        self.assertTrue((self.root/'claim').exists())
        self.assertEqual(self.abort_success()['status'],'confirmed')

    def test_final_receipt_failure_never_releases_claim(self):
        self.prepare()
        original=self.owner._emit
        def emit(event,**fields):
            if event=='cleanup-confirmed':
                raise OSError('PRIVATE')
            return original(event,**fields)
        with patch.object(self.owner,'_emit',side_effect=emit):
            result=self.abort_success()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertTrue((self.root/'claim').exists())
        self.assertNotIn('PRIVATE',str(result))

    def test_resource_and_command_bounds_refuse_without_side_effect(self):
        for argv, memory,pids,wait in [(['relative'],1024**3,16,5),(['/runtime'],True,16,5),
                                     (['/runtime'],1024**3,True,5),(['/runtime'],1024**3,16,float('nan')),
                                     (['/runtime','bad\x00'],1024**3,16,5)]:
            with self.subTest(argv=argv,memory=memory,pids=pids,wait=wait),self.assertRaises(ValueError):
                self.owner.prepare(argv,memory_bytes=memory,pids=pids,handshake_seconds=wait)
        self.assertFalse((self.root/'claim').exists())

    def test_direct_child_disappearance_still_obtains_wait_receipt(self):
        self.prepare()
        self.owner.process.terminate.side_effect=ProcessLookupError()
        self.assertEqual(self.abort_success()['status'],'confirmed')
        self.assertIsNone(self.owner.process)

    def test_ambiguous_release_write_blocks_a_second_release(self):
        self.prepare()
        self.owner.process.stdin=Mock()
        self.owner.process.stdin.write.side_effect=BrokenPipeError('PRIVATE')
        with self.assertRaises(BrokenPipeError):
            self.owner.release()
        self.assertEqual(self.owner.state,'release-uncertain')
        with self.assertRaises(RuntimeError):
            self.owner.release()
        self.assertTrue((self.root/'claim').exists())

    def test_edited_claim_is_not_removed_after_other_receipts(self):
        self.prepare()
        (self.root/'claim').write_text('another identity')
        self.assertEqual(self.abort_success()['status'],'unconfirmed')
        self.assertEqual((self.root/'claim').read_text(),'another identity')

    def test_duplicate_population_cannot_confirm_empty_scope(self):
        self.prepare()
        (self.owner.group/'cgroup.events').write_text('populated 1\npopulated 0\n')
        result=self.owner.abort(.1)
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['scope_empty'])
        self.assertTrue((self.root/'claim').exists())

    def test_wsl_storage_guard_refuses_linux_temporary_paths(self):
        with patch.object(scope,'windows_storage_required',return_value=True),self.assertRaises(ValueError):
            self.owner_for()

    def test_parent_root_or_unrelated_directory_is_refused(self):
        for parent in (self.cgroot,self.root):
            with self.subTest(parent=parent),self.assertRaises(ValueError):
                scope.OwnedCgroupWorkload(parent,self.root/'other-claim',self.root/'other-journal')

    def test_existing_group_is_not_adopted(self):
        # Real cgroup mkdir is exclusive; simulated interfaces exercise the same refusal.
        self.owner.group.mkdir()
        with self.assertRaises(FileExistsError):
            self.owner._make_group(1024**3,16)
        self.assertFalse(self.owner.group_owned)

    def test_native_cpu_prepare_handshake_and_wait_with_simulated_cgroup(self):
        marker=self.root/'cpu-executed'
        with patch.object(self.owner,'_make_group',side_effect=self.make_group):
            self.owner.prepare([sys.executable,'-I','-S','-c',
                f'from pathlib import Path; Path({str(marker)!r}).write_text("cpu-only")'],
                memory_bytes=1024**3,pids=16)
        try:
            self.assertEqual(self.owner.state,'paused')
            self.assertFalse(marker.exists())
            self.owner.release()
            self.assertEqual(self.owner.process.wait(timeout=5),0)
            self.assertTrue(marker.exists())
            self.assertEqual(self.abort_success()['status'],'confirmed')
        finally:
            child=self.owner.process
            if child is not None:
                if child.stdin is not None and not child.stdin.closed:
                    child.stdin.close()
                if child.poll() is None:
                    child.kill();child.wait(timeout=5)


@unittest.skipUnless(sys.platform=='linux','Native Linux CPU bootstrap only.')
class BootstrapTests(unittest.TestCase):
    def test_actual_cpu_child_waits_for_release_and_does_not_execute_on_eof(self):
        import os
        import select
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); procs=root/'fake-cgroup.procs'; marker=root/'executed'
            for released in (False,True):
                read_fd,write_fd=os.pipe();token='a'*32
                child=subprocess.Popen([sys.executable,'-I','-S','-c',scope.BOOTSTRAP,str(procs),str(write_fd),token,
                    sys.executable,'-I','-S','-c',f'from pathlib import Path; Path({str(marker)!r}).write_text("cpu-only")'],
                    pass_fds=(write_fd,),stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                os.close(write_fd)
                try:
                    self.assertTrue(select.select([read_fd],[],[],5)[0])
                    self.assertEqual(os.read(read_fd,32),token.encode())
                    self.assertEqual(procs.read_text(),str(child.pid))
                    self.assertFalse(marker.exists())
                    if released:
                        child.stdin.write((token+'\n').encode());child.stdin.flush()
                    child.stdin.close()
                    self.assertEqual(child.wait(timeout=5),0 if released else 125)
                    self.assertEqual(marker.exists(),released)
                finally:
                    os.close(read_fd)
                    if not child.stdin.closed:
                        child.stdin.close()
                    if child.poll() is None:
                        child.kill();child.wait(timeout=5)


if __name__=='__main__':
    unittest.main()
