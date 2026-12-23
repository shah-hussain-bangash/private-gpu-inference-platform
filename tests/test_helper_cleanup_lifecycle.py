"""Mocked helper owners plus a Linux-only private-pipe check; no cgroup/model is created."""
import json
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from rehearsal.workload_bridge import OwnedCpuBridge
from rehearsal.workload_helper import CpuSession, bundle_digest

RUN='a'*32
SCOPE='c'*32
FIELDS=dict(task='cpu-timer-v1',duration_seconds=1,memory_bytes=64*1024**2,pids=2,
            parent='/sys/fs/cgroup/approved-fixture',claim='/private/claim',journal='/private/journal')


class CleanupLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.session=CpuSession(RUN)

    def call(self,op,**fields):
        return self.session.dispatch(dict(schema_version=1,run_id=RUN,seq=self.session.seq+1,op=op,**fields))

    def test_abort_before_prepare_cannot_create_workload_then_reuse_empty_cleanup(self):
        first=self.call('abort')
        self.assertTrue(first['cleanup']['no_workload_created'])
        owner=Mock(state='paused',run_id=SCOPE)
        with patch('rehearsal.workload_helper.OwnedCgroupWorkload',return_value=owner) as factory:
            prepared=self.call('prepare',**FIELDS)
            final=self.call('abort')
        self.assertFalse(prepared['ok'])
        factory.assert_not_called()
        self.assertIs(final['cleanup'],first['cleanup'])
        self.assertIsNone(self.session.owner)

    def test_unconfirmed_abort_cannot_be_followed_by_workload_release(self):
        owner=Mock(state='paused',run_id=SCOPE)
        owner.abort.return_value={'status':'unconfirmed'}
        self.session.owner=owner
        aborted=self.call('abort')
        self.assertEqual(aborted['cleanup']['status'],'unconfirmed')
        released=self.call('release')
        self.assertFalse(released['ok'])
        owner.release.assert_not_called()
        self.assertEqual(released['scope_run_id'],SCOPE)

    def test_direct_cleanup_failure_or_cancellation_still_blocks_release(self):
        for error in (OSError('PRIVATE'),KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                self.session=CpuSession(RUN)
                owner=Mock(state='paused',run_id=SCOPE)
                owner.abort.side_effect=error
                self.session.owner=owner
                with self.assertRaises(type(error)) as raised:
                    self.session.clean()
                self.assertIs(raised.exception,error)
                released=self.call('release')
                self.assertFalse(released['ok'])
                owner.release.assert_not_called()
                self.assertNotIn('PRIVATE',json.dumps(released))

    def test_unconfirmed_cleanup_can_be_retried_without_reenabling_release(self):
        owner=Mock(state='paused',run_id=SCOPE)
        receipt={'status':'confirmed','child_wait':True,'scope_empty':True}
        owner.abort.side_effect=[{'status':'unconfirmed'},receipt]
        self.session.owner=owner
        self.assertEqual(self.call('abort')['cleanup']['status'],'unconfirmed')
        self.assertFalse(self.call('release')['ok'])
        second=self.call('abort')
        self.assertIs(second['cleanup'],receipt)
        self.assertIs(self.call('exit')['cleanup'],receipt)
        self.assertEqual(owner.abort.call_count,2)
        owner.release.assert_not_called()

    def test_fresh_prepare_release_abort_exit_remain_valid_and_receipt_idempotent(self):
        owner=Mock(state='paused',run_id=SCOPE)
        owner.abort.return_value={'status':'confirmed','child_wait':True,'scope_empty':True}
        with patch('rehearsal.workload_helper.OwnedCgroupWorkload',return_value=owner):
            self.assertTrue(self.call('prepare',**FIELDS)['ok'])
        self.assertTrue(self.call('release')['ok'])
        owner.release.assert_called_once()
        aborted=self.call('abort')
        exited=self.call('exit')
        self.assertTrue(aborted['ok'] and exited['ok'])
        self.assertIs(exited['cleanup'],aborted['cleanup'])
        self.assertEqual(exited['scope_run_id'],SCOPE)
        owner.abort.assert_called_once_with(wait_seconds=1)


@unittest.skipUnless(sys.platform=='linux','Native Linux private pipe; never prepares a cgroup.')
class NativeCleanupLifecycleTests(unittest.TestCase):
    def test_abort_then_prepare_is_refused_before_missing_parent_lookup(self):
        bridge=OwnedCpuBridge(RUN,bundle_digest())
        bridge.start([sys.executable,'-E','-s','-m','rehearsal.workload_helper',
                      '--run-id',RUN,'--bundle-sha256',bundle_digest(),'--lease-seconds','3'],subprocess.DEVNULL)
        self.addCleanup(bridge.cleanup)
        bridge.hello()
        first=bridge.request('abort')
        self.assertTrue(first['cleanup']['no_workload_created'])
        prepared=bridge.request('prepare',**FIELDS)
        self.assertFalse(prepared['ok'])
        self.assertEqual(prepared['error_type'],'ValueError')
        self.assertIsNone(prepared['scope_run_id'])
        self.assertEqual(bridge.cleanup()['status'],'confirmed')


if __name__=='__main__':
    unittest.main()
