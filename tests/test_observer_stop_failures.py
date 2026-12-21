"""Simulated native-observer stop failures; no subprocess is started by these tests."""
from io import BytesIO
import json
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from rehearsal.workload_watchdog import NativeHostObserver


class ObserverStopTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.observer=NativeHostObserver(Path(temp.name)/'host.jsonl',1,1,2)
        self.child=Mock()
        self.child.poll.return_value=None
        self.child.wait.return_value=0
        self.observer.process=self.child
        self.observer.log=BytesIO()
        self.addCleanup(self.observer.log.close)

    def test_signal_cancellation_still_waits_closes_parent_log_and_reraises(self):
        error=KeyboardInterrupt()
        self.child.terminate.side_effect=error
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.observer.stop()
        self.assertIs(raised.exception,error)
        self.child.wait.assert_called_once_with(timeout=3)
        self.assertTrue(self.observer.log.closed)
        self.assertIs(self.observer.process,self.child)

    def test_failed_wait_still_closes_parent_log_without_confirming_cleanup(self):
        self.child.wait.side_effect=OSError('PRIVATE')
        result=self.observer.stop()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['wait_receipt'])
        self.assertTrue(self.observer.log.closed)
        self.assertNotIn('PRIVATE',json.dumps(result))

    def test_uncertain_creation_closes_parent_log_but_never_invents_wait_receipt(self):
        self.observer.process=None
        self.observer.spawn_uncertain=True
        result=self.observer.stop()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['wait_receipt'])
        self.assertTrue(self.observer.log.closed)
        self.child.terminate.assert_not_called()
        self.child.wait.assert_not_called()

    def test_signal_error_does_not_skip_wait_or_silently_become_confirmed(self):
        self.child.terminate.side_effect=OSError('PRIVATE')
        result=self.observer.stop()
        self.child.wait.assert_called_once_with(timeout=3)
        self.assertTrue(result['wait_receipt'])
        self.assertEqual(result['status'],'unconfirmed')
        self.assertEqual(result['failures']['signal'],'OSError')
        self.assertTrue(self.observer.log.closed)
        self.assertNotIn('PRIVATE',json.dumps(result))

    def test_wait_cancellation_survives_later_log_close_cancellation(self):
        first=KeyboardInterrupt()
        self.child.wait.side_effect=first
        self.observer.log=Mock()
        self.observer.log.close.side_effect=SystemExit('PRIVATE')
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.observer.stop()
        self.assertIs(raised.exception,first)
        self.observer.log.close.assert_called_once()
        self.assertIs(self.observer.process,self.child)

    def test_log_close_cancellation_after_wait_is_reraised(self):
        first=SystemExit('PRIVATE')
        self.observer.log=Mock()
        self.observer.log.close.side_effect=first
        with self.assertRaises(SystemExit) as raised:
            self.observer.stop()
        self.assertIs(raised.exception,first)
        self.child.wait.assert_called_once_with(timeout=3)

    def test_log_close_failure_cannot_confirm_even_after_child_wait(self):
        self.observer.log=Mock()
        self.observer.log.close.side_effect=RuntimeError('PRIVATE')
        result=self.observer.stop()
        self.assertTrue(result['wait_receipt'])
        self.assertEqual(result['status'],'unconfirmed')
        self.assertEqual(result['failures']['log_close'],'RuntimeError')
        self.assertNotIn('PRIVATE',json.dumps(result))

    def test_disappearance_during_timeout_kill_still_requires_and_obtains_wait(self):
        self.child.wait.side_effect=[subprocess.TimeoutExpired('owned',3),0]
        self.child.kill.side_effect=ProcessLookupError()
        result=self.observer.stop()
        self.assertEqual(result['status'],'confirmed')
        self.assertTrue(result['wait_receipt'])
        self.assertEqual(self.child.wait.call_count,2)
        self.child.kill.assert_called_once()
        self.assertTrue(self.observer.log.closed)

    def test_no_created_child_closes_parent_log_without_signalling_anything(self):
        self.observer.process=None
        result=self.observer.stop()
        self.assertEqual(result['status'],'confirmed')
        self.assertTrue(self.observer.log.closed)
        self.child.terminate.assert_not_called()
        self.child.wait.assert_not_called()


if __name__=='__main__':
    unittest.main()
