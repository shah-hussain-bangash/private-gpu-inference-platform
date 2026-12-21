"""Simulated owned launcher and private RPC cleanup; no subprocess or WSL is started."""
import json
import subprocess
import unittest
from unittest.mock import Mock

from rehearsal.workload_bridge import BridgeError, OwnedCpuBridge
from rehearsal.workload_helper import bundle_digest


class BridgeCancellationTests(unittest.TestCase):
    def setUp(self):
        self.bridge=OwnedCpuBridge('a'*32,bundle_digest())
        self.child=Mock(returncode=0)
        self.child.stdin=Mock(closed=False)
        self.child.stdout=Mock(closed=False)
        self.child.poll.return_value=None
        self.child.wait.return_value=0
        self.bridge.process=self.child
        self.bridge.reader=Mock()
        self.bridge.reader.is_alive.return_value=False
        self.bridge.hello_confirmed=True
        self.bridge.request=Mock(return_value={'ok':True,'cleanup':{'status':'confirmed'}})

    def test_abort_cancellation_waits_owned_launcher_and_closes_pipes_before_reraise(self):
        error=KeyboardInterrupt()
        self.bridge.request.side_effect=error
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.bridge.cleanup()
        self.assertIs(raised.exception,error)
        self.child.terminate.assert_called_once()
        self.child.wait.assert_called_once_with(timeout=2)
        self.child.stdin.close.assert_called_once()
        self.child.stdout.close.assert_called_once()
        self.assertIsNone(self.bridge.last_cleanup)
        self.assertIs(self.bridge.process,self.child)

    def test_cancelled_pipe_close_does_not_skip_other_pipe_or_cache_success(self):
        self.bridge.request.side_effect=BridgeError('PRIVATE')
        error=SystemExit('PRIVATE')
        self.child.stdin.close.side_effect=error
        with self.assertRaises(SystemExit) as raised:
            self.bridge.cleanup()
        self.assertIs(raised.exception,error)
        self.child.wait.assert_called_once_with(timeout=2)
        self.child.stdout.close.assert_called_once()
        self.assertIsNone(self.bridge.last_cleanup)

    def test_signal_cancellation_still_waits_and_preserves_original_abort_interrupt(self):
        first=KeyboardInterrupt()
        self.bridge.request.side_effect=first
        self.child.terminate.side_effect=SystemExit('PRIVATE')
        self.child.wait.side_effect=[subprocess.TimeoutExpired('owned',2),0]
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.bridge.cleanup()
        self.assertIs(raised.exception,first)
        self.assertEqual(self.child.wait.call_count,2)
        self.child.kill.assert_called_once()
        self.child.stdout.close.assert_called_once()
        self.assertIsNone(self.bridge.last_cleanup)

    def test_wait_cancellation_preserves_first_interrupt_without_claiming_pipe_cleanup(self):
        first=KeyboardInterrupt()
        self.bridge.request.side_effect=first
        self.child.wait.side_effect=SystemExit('PRIVATE')
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.bridge.cleanup()
        self.assertIs(raised.exception,first)
        self.child.stdin.close.assert_not_called()
        self.child.stdout.close.assert_not_called()
        self.assertIsNone(self.bridge.last_cleanup)
        self.assertIs(self.bridge.process,self.child)

    def test_hello_cancellation_attempts_owned_launcher_cleanup_without_request(self):
        self.bridge.hello_confirmed=False
        first=SystemExit('PRIVATE')
        self.bridge.hello=Mock(side_effect=first)
        with self.assertRaises(SystemExit) as raised:
            self.bridge.cleanup()
        self.assertIs(raised.exception,first)
        self.bridge.request.assert_not_called()
        self.child.terminate.assert_called_once()
        self.child.wait.assert_called_once_with(timeout=2)
        self.child.stdout.close.assert_called_once()
        self.assertIsNone(self.bridge.last_cleanup)

    def test_pending_drain_cancellation_retains_pending_and_sends_no_abort_rpc(self):
        self.bridge.pending=(1,'prepare')
        first=KeyboardInterrupt()
        self.bridge._receive=Mock(side_effect=first)
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.bridge.cleanup()
        self.assertIs(raised.exception,first)
        self.assertEqual(self.bridge.pending,(1,'prepare'))
        self.bridge.request.assert_not_called()
        self.child.wait.assert_called_once_with(timeout=2)
        self.child.stdout.close.assert_called_once()
        self.assertIsNone(self.bridge.last_cleanup)

    def test_ordinary_close_failure_is_sanitized_and_other_pipe_is_attempted(self):
        self.bridge.request.side_effect=BridgeError('PRIVATE')
        self.child.stdin.close.side_effect=RuntimeError('PRIVATE')
        result=self.bridge.cleanup()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['remote_scope_confirmed'])
        self.assertTrue(result['helper_wait'])
        self.assertEqual(result['pipe_close_errors'],{'stdin':'RuntimeError'})
        self.child.stdout.close.assert_called_once()
        self.assertNotIn('PRIVATE',json.dumps(result))
        self.assertIsNone(self.bridge.last_cleanup)

    def test_valid_receipts_wait_and_reader_exit_still_cache_success(self):
        result=self.bridge.cleanup()
        self.assertEqual(result['status'],'confirmed')
        self.assertTrue(result['remote_scope_confirmed'])
        self.assertTrue(result['helper_wait'])
        self.assertIs(self.bridge.cleanup(),result)
        self.assertEqual([call.args[0] for call in self.bridge.request.call_args_list],['abort','exit'])
        self.child.wait.assert_called_once_with(timeout=5)
        self.child.terminate.assert_not_called()
        self.child.kill.assert_not_called()


if __name__=='__main__':
    unittest.main()
