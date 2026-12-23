"""Fake owned handles for failure paths; real Windows lifecycle evidence is separate."""

from io import BytesIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock,patch

from rehearsal import owned_cpu_fixture as fixture


class OwnerTests(unittest.TestCase):
    def owner(self,directory,child):
        owner = fixture.OwnedCpuTimer(Path(directory)/'timer.log')
        with patch.object(fixture,'_spawn_timer',return_value=child):
            owner.start()
        return owner

    def child(self,alive=True):
        child = Mock()
        child.poll.return_value = None if alive else 0
        child.returncode = 0
        return child

    def test_fixed_child_is_waited_even_if_already_exited(self):
        with tempfile.TemporaryDirectory() as directory:
            child = self.child(False)
            owner = self.owner(directory,child)
            result = owner.stop()
            child.terminate.assert_not_called()
            child.wait.assert_called_once()
            self.assertTrue(result['wait_receipt'])
            self.assertEqual(result['status'],'confirmed')
            self.assertTrue(owner.ownership_clear)

    def test_absence_on_terminate_still_requires_wait_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            child = self.child()
            child.terminate.side_effect = ProcessLookupError('PRIVATE')
            owner = self.owner(directory,child)
            result = owner.stop()
            child.wait.assert_called_once()
            self.assertTrue(result['wait_receipt'])
            self.assertEqual(result['status'],'confirmed')

    def test_timeout_escalates_once_only_on_owned_handle(self):
        with tempfile.TemporaryDirectory() as directory:
            child = self.child()
            child.wait.side_effect = [subprocess.TimeoutExpired('fixed fixture',1),0]
            owner = self.owner(directory,child)
            result = owner.stop()
            child.terminate.assert_called_once()
            child.kill.assert_called_once()
            self.assertEqual(child.wait.call_count,2)
            self.assertEqual(result['status'],'confirmed')

    def test_unconfirmed_cleanup_retains_state_blocks_start_and_can_retry_same_handle(self):
        with tempfile.TemporaryDirectory() as directory:
            child = self.child()
            child.wait.side_effect = subprocess.TimeoutExpired('PRIVATE',1)
            owner = self.owner(directory,child)
            result = owner.stop()
            self.assertEqual(result['status'],'unconfirmed')
            self.assertFalse(owner.ownership_clear)
            self.assertFalse(owner._log.closed)
            self.assertIs(owner._process,child)
            with patch.object(fixture,'_spawn_timer') as spawn,self.assertRaises(RuntimeError):
                owner.start()
            spawn.assert_not_called()
            self.assertNotIn('PRIVATE',str(result))
            child.wait.side_effect = None
            self.assertEqual(owner.stop()['status'],'confirmed')
            self.assertTrue(owner.ownership_clear)

    def test_signal_failure_is_not_silently_labelled_clean(self):
        with tempfile.TemporaryDirectory() as directory:
            child = self.child()
            child.terminate.side_effect = OSError('/PRIVATE/token')
            owner = self.owner(directory,child)
            result = owner.stop()
            self.assertEqual(result['status'],'unconfirmed')
            self.assertEqual(result['failures'],{'owned_child':'OSError'})
            child.wait.assert_not_called()
            child.terminate.side_effect = None
            self.assertEqual(owner.stop()['status'],'confirmed')

    def test_interrupted_wait_preserves_exception_and_owned_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            child = self.child()
            error = KeyboardInterrupt()
            child.wait.side_effect = error
            owner = self.owner(directory,child)
            with self.assertRaises(KeyboardInterrupt) as caught:
                owner.stop()
            self.assertIs(caught.exception,error)
            self.assertIs(owner._process,child)
            self.assertFalse(owner.ownership_clear)
            self.assertEqual(owner.last_cleanup['status'],'unconfirmed')
            child.wait.side_effect = None
            self.assertEqual(owner.stop()['status'],'confirmed')

    def test_spawn_error_is_unconfirmed_not_an_automatic_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            owner = fixture.OwnedCpuTimer(Path(directory)/'timer.log')
            with patch.object(fixture,'_spawn_timer',side_effect=OSError('PRIVATE')),self.assertRaises(OSError):
                owner.start()
            self.assertEqual(owner.stop()['status'],'unconfirmed')
            self.assertFalse(owner.ownership_clear)
            with self.assertRaises(RuntimeError): owner.start()

    def test_exclusive_log_and_source_storage_refuse_before_spawn(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'timer.log'
            path.write_bytes(b'KEEP')
            with patch.object(fixture,'_spawn_timer') as spawn,self.assertRaises(FileExistsError):
                fixture.OwnedCpuTimer(path).start()
            spawn.assert_not_called()
            self.assertEqual(path.read_bytes(),b'KEEP')
            with patch.object(fixture,'SOURCE_ROOT',Path(directory)),self.assertRaises(ValueError):
                fixture.OwnedCpuTimer(Path(directory)/'new.log')

    def test_lifecycle_overlap_and_invalid_durations_do_not_spawn(self):
        with tempfile.TemporaryDirectory() as directory:
            owner = fixture.OwnedCpuTimer(Path(directory)/'timer.log')
            for value in (0,61,True,1.5):
                with self.assertRaises(ValueError): owner.start(value)
            owner._lock.acquire()
            try:
                with self.assertRaises(RuntimeError): owner.start()
                with self.assertRaises(RuntimeError): owner.stop()
            finally:
                owner._lock.release()
            self.assertTrue(owner.ownership_clear)

    def test_log_close_failure_retains_attempt_until_confirmed(self):
        with tempfile.TemporaryDirectory() as directory:
            owner = self.owner(directory,self.child(False))
            actual = owner._log
            fake = Mock(wraps=BytesIO())
            fake.close.side_effect = OSError('PRIVATE')
            owner._log = fake
            self.assertEqual(owner.stop()['status'],'unconfirmed')
            self.assertFalse(owner.ownership_clear)
            fake.close.side_effect = None
            self.assertEqual(owner.stop()['status'],'confirmed')
            actual.close()

    def test_cleanup_uncertainty_never_overwrites_original_failure_or_cancellation(self):
        unconfirmed = {'timer':{'status':'unconfirmed'}}
        self.assertEqual(fixture.final_status('completed',unconfirmed),'failed')
        self.assertEqual(fixture.final_status('completed',{}),'failed')
        self.assertEqual(fixture.final_status('cancelled',unconfirmed),'cancelled')
        self.assertEqual(fixture.final_status('failed',unconfirmed),'failed')
        self.assertEqual(fixture.final_status('completed',{'timer':{'status':'confirmed'}}),'completed')


if __name__ == '__main__':
    unittest.main()
