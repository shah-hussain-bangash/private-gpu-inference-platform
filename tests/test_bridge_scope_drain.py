"""Simulated private-pipe replies; no helper, WSL, cgroup or model is started."""
from io import BytesIO
import json
import unittest
from unittest.mock import Mock

from rehearsal.workload_bridge import OwnedCpuBridge
from rehearsal.workload_helper import bundle_digest

RUN='a'*32
SCOPE='c'*32
OTHER='d'*32


class ScopeDrainTests(unittest.TestCase):
    def bridge(self,op='prepare',scope=SCOPE,known_scope=None,ok=True,abort_scope=SCOPE):
        bridge=OwnedCpuBridge(RUN,bundle_digest())
        bridge.process=Mock(stdin=BytesIO(),stdout=BytesIO(),returncode=0)
        bridge.process.poll.return_value=0
        bridge.reader=Mock()
        bridge.reader.is_alive.return_value=False
        bridge.hello_confirmed=True
        bridge.sequence=1
        bridge.pending=(1,op)
        bridge.scope_run_id=known_scope
        for seq,action,identity,success in [(1,op,scope,ok),(2,'abort',abort_scope,True),(3,'exit',abort_scope,True)]:
            reply=dict(schema_version=1,run_id=RUN,seq=seq,op=action,ok=success,scope_run_id=identity)
            if action in ('abort','exit'):
                reply['cleanup']={'status':'confirmed'}
            bridge.messages.put_nowait(reply)
        return bridge

    def test_interrupted_request_pins_late_prepare_reply_during_cleanup(self):
        bridge=self.bridge()
        bridge.sequence=0;bridge.pending=None
        calls=0
        error=RuntimeError('PRIVATE')
        def tick():
            nonlocal calls
            calls+=1
            if calls==2:
                raise error
        with self.assertRaises(RuntimeError) as raised:
            bridge.request('prepare',tick=tick)
        self.assertIs(raised.exception,error)
        self.assertEqual(bridge.pending,(1,'prepare'))
        self.assertEqual(bridge.cleanup()['status'],'confirmed')
        self.assertEqual(bridge.scope_run_id,SCOPE)

    def test_drained_prepare_pins_scope_before_abort_and_exit(self):
        bridge=self.bridge()
        result=bridge.cleanup()
        self.assertEqual(result['status'],'confirmed')
        self.assertEqual(bridge.scope_run_id,SCOPE)
        self.assertIsNone(bridge.pending)
        self.assertEqual(bridge.sequence,3)

    def test_drained_successful_prepare_without_scope_cannot_confirm_cleanup(self):
        bridge=self.bridge(scope=None)
        result=bridge.cleanup()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['remote_scope_confirmed'])
        self.assertTrue(bridge.protocol_failed)
        self.assertEqual(bridge.pending,(1,'prepare'))
        self.assertEqual(bridge.sequence,1)

    def test_drained_prepare_with_invalid_scope_cannot_confirm_cleanup(self):
        bridge=self.bridge(scope='PRIVATE')
        result=bridge.cleanup()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertTrue(bridge.protocol_failed)
        self.assertEqual(bridge.sequence,1)
        self.assertNotIn('PRIVATE',json.dumps(result))

    def test_abort_cannot_switch_away_from_drained_preparation_scope(self):
        bridge=self.bridge(abort_scope=OTHER)
        result=bridge.cleanup()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['remote_scope_confirmed'])
        self.assertTrue(bridge.protocol_failed)
        self.assertEqual(bridge.scope_run_id,SCOPE)
        self.assertEqual(bridge.sequence,2)

    def test_drained_status_cannot_change_known_scope(self):
        bridge=self.bridge(op='status',scope=OTHER,known_scope=SCOPE)
        result=bridge.cleanup()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertFalse(result['remote_scope_confirmed'])
        self.assertTrue(bridge.protocol_failed)
        self.assertEqual(bridge.pending,(1,'status'))
        self.assertEqual(bridge.sequence,1)

    def test_failed_prepare_with_created_scope_is_still_bound_during_cleanup(self):
        bridge=self.bridge(ok=False)
        self.assertEqual(bridge.cleanup()['status'],'confirmed')
        self.assertEqual(bridge.scope_run_id,SCOPE)

    def test_matching_drained_status_can_finish_cleanup(self):
        bridge=self.bridge(op='status',known_scope=SCOPE)
        self.assertEqual(bridge.cleanup()['status'],'confirmed')
        self.assertEqual(bridge.scope_run_id,SCOPE)

    def test_refused_prepare_without_created_scope_can_clean_up(self):
        bridge=self.bridge(scope=None,ok=False,abort_scope=None)
        self.assertEqual(bridge.cleanup()['status'],'confirmed')
        self.assertIsNone(bridge.scope_run_id)


if __name__=='__main__':
    unittest.main()
