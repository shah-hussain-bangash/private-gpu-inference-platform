"""Simulated coordinator/kernel behavior and real CPU-only private helper pipes."""

from dataclasses import replace
from io import StringIO, BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from rehearsal import workload_watchdog as watchdog
from rehearsal.host_monitor_guard import assess
from rehearsal import windows_host_monitor as monitor
from rehearsal.workload_bridge import OwnedCpuBridge, BridgeError
from rehearsal.workload_helper import CpuSession, bundle_digest
from test_host_monitor_guard import prefix, NOW, RUN, IMPLEMENTATION
from test_windows_host_monitor import memory


class HostContractTests(unittest.TestCase):
    def test_caller_nonce_is_pinned_before_first_observation(self):
        stream=StringIO()
        monitor.observe(stream,samples=1,interval=1,minimum_headroom_mib=1,run_id=RUN,
                        sampler=memory,write=lambda output,row:output.write(json.dumps(row)+'\n'))
        self.assertTrue(all(json.loads(line)['run_id']==RUN for line in stream.getvalue().splitlines()))
        for nonce in ('PRIVATE',True,'a'*31):
            target=StringIO()
            with self.subTest(nonce=nonce),self.assertRaises(ValueError):
                monitor.observe(target,samples=1,interval=1,minimum_headroom_mib=1,run_id=nonce)
            self.assertEqual(target.getvalue(),'')

    def test_physical_floor_uses_the_same_hashed_snapshot(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'host.jsonl'
            path.write_text(''.join(json.dumps(row)+'\n' for row in prefix()))
            kwargs=dict(expected_run_id=RUN,expected_implementation_sha256=IMPLEMENTATION,
                        expected_floor_mib=1,observer_alive=True,max_age_seconds=2,now=NOW)
            original=assess(path,**kwargs)
            low=assess(path,minimum_physical_mib=2,**kwargs)
            self.assertEqual(original['status'],'current-within-observation-bound')
            self.assertEqual(low['journal_sha256'],original['journal_sha256'])
            self.assertEqual(low['status'],'hold')
            self.assertIn('physical-floor-breach',low['reasons'])
            self.assertEqual(low['latest_physical_available_bytes'],1024**2)
            with self.assertRaises(ValueError):
                assess(path,minimum_physical_mib=True,**kwargs)

    def test_owned_observer_death_holds_identical_fresh_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'host.jsonl';path.write_text(''.join(json.dumps(row)+'\n' for row in prefix()))
            observer=watchdog.NativeHostObserver(path,1,1,2)
            observer.run_id=RUN;observer.source_sha256=IMPLEMENTATION
            observer.process=Mock();observer.process.poll.return_value=None
            with patch.object(watchdog,'assess',side_effect=lambda *a,**kw:assess(*a,now=NOW,**kw)):
                self.assertEqual(observer.check()['status'],'current-within-observation-bound')
                observer.process.poll.return_value=0
                result=observer.check()
            self.assertEqual(result['status'],'hold')
            self.assertIn('observer-not-confirmed-running',result['reasons'])

    def test_already_exited_observer_still_waited(self):
        with tempfile.TemporaryDirectory() as temp:
            observer=watchdog.NativeHostObserver(Path(temp)/'host',1,1,2)
            child=Mock();child.poll.return_value=0;observer.process=child;observer.log=BytesIO()
            self.assertEqual(observer.stop()['status'],'confirmed')
            child.wait.assert_called_once();child.terminate.assert_not_called()


class SessionTests(unittest.TestCase):
    def request(self,session,op,**fields):
        return session.dispatch(dict(schema_version=1,run_id=RUN,seq=session.seq+1,op=op,**fields))

    def test_model_and_arbitrary_command_are_rejected_before_owner_creation(self):
        for fields in ({'task':'model','duration_seconds':1,'memory_bytes':1024**3,'pids':8,
                        'parent':'/private','claim':'/private','journal':'/private'},
                       {'argv':['/private/model']}):
            session=CpuSession(RUN)
            with patch('rehearsal.workload_helper.OwnedCgroupWorkload') as owner:
                result=self.request(session,'prepare',**fields)
            self.assertFalse(result['ok']);owner.assert_not_called()
            self.assertNotIn('private',json.dumps(result))
            self.assertTrue(self.request(session,'abort')['cleanup']['no_workload_created'])

    def test_sequence_nonce_schema_and_duplicate_release_are_not_accepted(self):
        for change in ({'seq':True},{'seq':2},{'run_id':'b'*32},{'schema_version':True},{'op':[]}):
            session=CpuSession(RUN);raw=dict(schema_version=1,run_id=RUN,seq=1,op='status');raw.update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                session.dispatch(raw)
        session=CpuSession(RUN)
        self.assertFalse(self.request(session,'release')['ok'])
        self.assertIsNone(session.owner)

    def test_scope_receipt_uncertainty_is_preserved(self):
        session=CpuSession(RUN);session.owner=Mock(state='claimed',run_id=RUN)
        session.owner.abort.return_value={'status':'unconfirmed'}
        result=self.request(session,'abort')
        self.assertEqual(result['cleanup']['status'],'unconfirmed')
        session.owner.abort.assert_called_once_with(wait_seconds=1)


@unittest.skipUnless(sys.platform=='linux','Real private helper subprocess uses Linux, no cgroup prepare.')
class NativePipeTests(unittest.TestCase):
    def start(self,lease='3'):
        bridge=OwnedCpuBridge(RUN,bundle_digest())
        bridge.start([sys.executable,'-E','-s','-m','rehearsal.workload_helper',
                      '--run-id',RUN,'--bundle-sha256',bundle_digest(),'--lease-seconds',lease],subprocess.DEVNULL)
        self.addCleanup(bridge.cleanup)
        bridge.hello()
        return bridge

    def test_native_hello_status_and_confirmed_no_workload_cleanup(self):
        bridge=self.start()
        self.assertTrue(bridge.request('status')['ok'])
        result=bridge.cleanup()
        self.assertEqual(result['status'],'confirmed')
        self.assertTrue(result['remote_scope_confirmed'] and result['helper_wait'])
        self.assertEqual(bridge.cleanup(),result)

    def test_native_model_rejection_cannot_become_release(self):
        bridge=self.start()
        self.assertFalse(bridge.request('prepare',argv=['/private/model'])['ok'])
        self.assertFalse(bridge.request('release')['ok'])
        self.assertEqual(bridge.cleanup()['status'],'confirmed')

    def test_native_inflight_host_hold_drains_before_abort(self):
        bridge=self.start();calls=0
        def tick():
            nonlocal calls
            calls+=1
            if calls==2:
                raise watchdog.HostHold('PRIVATE')
        with self.assertRaises(watchdog.HostHold):
            bridge.request('status',tick=tick)
        self.assertIsNotNone(bridge.pending)
        self.assertEqual(bridge.cleanup()['status'],'confirmed')

    def test_native_no_heartbeat_ends_helper_and_is_not_a_clean_rpc_exit(self):
        bridge=self.start('.5')
        bridge.process.wait(timeout=3)
        self.assertEqual(bridge.process.returncode,2)
        result=bridge.cleanup()
        self.assertEqual(result['status'],'unconfirmed')
        self.assertTrue(result['helper_wait'])

    def test_bad_response_identity_cannot_pass(self):
        bridge=OwnedCpuBridge(RUN,bundle_digest())
        bridge.messages.put(dict(schema_version=1,run_id='b'*32,seq=0,op='hello',ok=True,cpu_only=True,bundle_sha256=bundle_digest()))
        with self.assertRaises(BridgeError):
            bridge.hello()
        self.assertTrue(bridge.protocol_failed)

    def test_native_duplicate_json_keys_are_rejected_without_echoing_input(self):
        bridge=self.start()
        bridge.process.stdin.write(b'{"schema_version":1,"schema_version":1,"private":"PRIVATE"}\n')
        bridge.process.stdin.flush()
        response=bridge.messages.get(timeout=3)
        self.assertEqual(response['op'],'failed')
        self.assertEqual(response['error_type'],'ValueError')
        self.assertNotIn('PRIVATE',json.dumps(response))
        bridge.process.wait(timeout=3)
        self.assertEqual(bridge.process.returncode,2)

    def test_unknown_response_boolean_schema_and_sequence_are_refused(self):
        for change in ({'schema_version':True},{'seq':True},{'ok':1},{'op':'model'}):
            bridge=OwnedCpuBridge(RUN,bundle_digest())
            value=dict(schema_version=1,run_id=RUN,seq=0,op='hello',ok=True,cpu_only=True,bundle_sha256=bundle_digest());value.update(change)
            bridge.messages.put(value)
            with self.subTest(change=change),self.assertRaises(BridgeError):
                bridge.hello()

    def test_reader_rejects_invalid_oversized_or_partial_frames_without_echo(self):
        for raw in (b'PRIVATE\n',b'x'*4097,b'{"private":"PRIVATE"}'):
            bridge=OwnedCpuBridge(RUN,bundle_digest());bridge.process=Mock(stdout=BytesIO(raw))
            bridge._read()
            value=bridge.messages.get_nowait()
            self.assertEqual(value,{'transport_failure':True})
            self.assertNotIn('PRIVATE',str(value))

    def test_invalid_wait_or_request_cannot_write_or_advance_sequence(self):
        bridge=self.start()
        for timeout in (0,True,float('nan')):
            with self.subTest(timeout=timeout),self.assertRaises(ValueError):
                bridge.request('status',timeout=timeout)
        self.assertEqual(bridge.sequence,0)
        self.assertIsNone(bridge.pending)
        self.assertTrue(bridge.request('status')['ok'])

    def test_changed_scope_identity_is_not_accepted(self):
        bridge=OwnedCpuBridge(RUN,bundle_digest());bridge.hello_confirmed=True
        bridge.process=Mock(stdin=BytesIO());bridge.scope_run_id='c'*32
        bridge.messages.put(dict(schema_version=1,run_id=RUN,seq=1,op='status',ok=True,scope_run_id='d'*32))
        with self.assertRaises(BridgeError):
            bridge.request('status')
        self.assertTrue(bridge.protocol_failed)
        self.assertIsNotNone(bridge.pending)


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        self.config=watchdog.CpuAttempt('Ubuntu','/approved/python','/sys/fs/cgroup/approved',
            self.root/'fixed.claim',self.root/'events.jsonl',self.root/'host.jsonl',1,1024**3,8,1,1)
        self.observer=Mock(run_id=RUN,source_sha256=IMPLEMENTATION)
        self.observer.check.return_value={'status':'current-within-observation-bound','journal_sha256':'c'*64,'reasons':[]}
        self.observer.stop.return_value={'status':'confirmed','wait_receipt':True}
        self.bridge=Mock()
        self.bridge.cleanup.return_value={'status':'confirmed','remote_scope_confirmed':True,'helper_wait':True}
        self.bridge.request.side_effect=self.respond
        self.owner=watchdog.CpuWatchdog(self.config)
        self.addCleanup(self.close_files)
        for target,value in [('NativeHostObserver',Mock(return_value=self.observer))]:
            p=patch.object(watchdog,target,value);p.start();self.addCleanup(p.stop)

    def close_files(self):
        for stream in (self.owner.claim,self.owner.journal,self.owner.error_log):
            if stream and not stream.closed:
                stream.close()

    def respond(self,op,tick=None,**fields):
        if tick:
            tick()
        return {'ok':True,'state':'paused' if op=='prepare' else 'released','scope_run_id':'d'*32,
                'child_exited':op=='status','child_returncode':0,'scope_populated':False}

    def execute(self):
        def start():
            self.owner.bridge=self.bridge;self.owner._host()
        with patch.object(watchdog.sys,'platform','win32'),patch.object(self.owner,'_running_distro'),\
             patch.object(self.owner,'_start_bridge',side_effect=start),\
             patch.object(watchdog,'wsl_path',side_effect=lambda p:'/mnt/c/fixture/'+Path(p).name):
            return self.owner.run()

    def test_fresh_observation_paused_release_and_confirmed_cleanup(self):
        report=self.execute()
        self.assertEqual(report['execution_status'],'completed')
        self.assertEqual(report['cleanup_status'],'confirmed')
        self.assertFalse(self.config.claim.exists())
        self.assertEqual([c.args[0] for c in self.bridge.request.call_args_list],['prepare','release','status'])
        rows=[json.loads(line) for line in self.config.journal.read_text().splitlines()]
        self.assertIn('cpu-release-authorized',[r['event'] for r in rows])
        self.assertEqual(rows[-1]['event'],'cleanup-observed')

    def test_existing_fixed_claim_blocks_before_observer_or_helper(self):
        self.config.claim.write_text('uncertain previous attempt')
        with self.assertRaises(FileExistsError):
            self.execute()
        self.observer.start.assert_not_called();self.bridge.request.assert_not_called()
        self.assertEqual(self.config.claim.read_text(),'uncertain previous attempt')

    def test_initial_breach_never_launches_or_releases_helper(self):
        self.observer.check.return_value={'status':'hold','reasons':['headroom-breach']}
        report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['failed_phase'],'observer-admission')
        self.bridge.request.assert_not_called()
        self.assertEqual(report['cleanup_status'],'confirmed')

    def test_loss_while_preparing_never_releases_and_always_aborts(self):
        def respond(op,tick=None,**fields):
            self.observer.check.return_value={'status':'hold','reasons':['observer-not-confirmed-running']}
            tick()
        self.bridge.request.side_effect=respond
        report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['failed_phase'],'prepare')
        self.assertEqual([c.args[0] for c in self.bridge.request.call_args_list],['prepare'])
        self.bridge.cleanup.assert_called_once();self.observer.stop.assert_called_once()

    def test_missing_delegation_stays_failed_despite_confirmed_cleanup(self):
        self.bridge.request.return_value={'ok':False,'state':'none','error_type':'PermissionError'}
        self.bridge.request.side_effect=None
        report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['helper_error_type'],'PermissionError')
        self.assertEqual(report['cleanup_status'],'confirmed')

    def test_unconfirmed_remote_scope_retains_global_claim_even_after_launcher_wait(self):
        self.bridge.cleanup.return_value={'status':'unconfirmed','helper_wait':True,'remote_scope_confirmed':False}
        report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertTrue(report['claim_retained'])
        self.assertEqual(report['cleanup_status'],'unconfirmed')

    def test_cancellation_is_reraised_after_both_owned_cleanups(self):
        error=KeyboardInterrupt()
        self.bridge.request.side_effect=error
        with self.assertRaises(KeyboardInterrupt) as raised:
            self.execute()
        self.assertIs(raised.exception,error)
        self.assertEqual(self.owner.last_report['execution_status'],'cancelled')
        self.bridge.cleanup.assert_called_once();self.observer.stop.assert_called_once()

    def test_failed_release_persistence_never_sends_release_token(self):
        original=self.owner._emit
        def emit(event,**fields):
            if event=='cpu-release-authorized':
                raise OSError('PRIVATE')
            return original(event,**fields)
        with patch.object(self.owner,'_emit',side_effect=emit):
            report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual([c.args[0] for c in self.bridge.request.call_args_list],['prepare'])
        self.assertNotIn('PRIVATE',json.dumps(report))

    def test_nonzero_cpu_exit_is_a_failed_execution(self):
        def respond(op,**fields):
            value=self.respond(op,**fields)
            if op=='status':value['child_returncode']=1
            return value
        self.bridge.request.side_effect=respond
        self.assertEqual(self.execute()['execution_status'],'failed')

    def descendant(self,**status):
        self.config=replace(self.config,task='cpu-descendant-v1',duration_seconds=3)
        self.owner=watchdog.CpuWatchdog(self.config)
        def respond(op,**fields):
            result=self.respond(op,**fields)
            if op=='status':
                result.update(scope_populated=True,descendant_session_confirmed=True)
                result.update(status)
            return result
        self.bridge.request.side_effect=respond

    def test_descendant_observation_requires_scoped_abort_and_all_cleanup_receipts(self):
        self.descendant()
        result=self.execute()
        self.assertEqual(result['execution_status'],'aborted-by-design')
        self.assertEqual(result['fixture_validation_status'],'passed')
        self.assertTrue(result['descendant_observed'])
        self.assertEqual(self.bridge.request.call_args_list[0].kwargs['task'],'cpu-descendant-v1')
        self.bridge.cleanup.assert_called_once()
        self.assertFalse(result['claim_retained'])
        events=[json.loads(line)['event'] for line in self.config.journal.read_text().splitlines()]
        self.assertIn('descendant-observed',events)

    def test_descendant_gone_before_observation_cannot_pass(self):
        self.descendant(scope_populated=False)
        result=self.execute()
        self.assertEqual(result['execution_status'],'failed')
        self.assertFalse(result['descendant_observed'])
        self.assertEqual(result['fixture_validation_status'],'failed')

    def test_descendant_parent_wait_without_empty_scope_receipt_retains_claim(self):
        self.descendant()
        self.bridge.cleanup.return_value={'status':'unconfirmed','helper_wait':True}
        result=self.execute()
        self.assertTrue(result['descendant_observed'])
        self.assertEqual(result['execution_status'],'failed')
        self.assertEqual(result['fixture_validation_status'],'failed')
        self.assertTrue(result['claim_retained'])

    def test_missing_session_or_population_receipt_cannot_pass(self):
        self.descendant(descendant_session_confirmed=False)
        self.assertEqual(self.execute()['fixture_validation_status'],'failed')

    def test_timer_parent_exit_with_populated_scope_does_not_complete(self):
        calls=0
        def respond(op,**fields):
            nonlocal calls
            value=self.respond(op,**fields)
            if op=='status':
                calls+=1
                value['scope_populated']=calls==1
            return value
        self.bridge.request.side_effect=respond
        result=self.execute()
        self.assertEqual(result['execution_status'],'completed')
        self.assertEqual(calls,2)

    def test_unknown_population_is_failure_even_with_successful_parent(self):
        def respond(op,**fields):
            value=self.respond(op,**fields)
            value['scope_populated']=1
            return value
        self.bridge.request.side_effect=respond
        self.assertEqual(self.execute()['execution_status'],'failed')

    def test_contract_paths_limits_and_physical_budget_are_explicit(self):
        for change in ({'duration_seconds':True},{'memory_bytes':3*1024**3},{'pids':True},
                       {'task':'model'},{'task':[]},{'task':'cpu-descendant-v1','duration_seconds':1},
                       {'physical_floor_mib':0},{'claim':Path('relative')},{'max_age_seconds':float('nan')},
                       {'observer_journal':self.config.journal}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                watchdog.CpuWatchdog(replace(self.config,**change))

    def test_inventory_check_never_starts_a_stopped_distro(self):
        for raw in ('Ubuntu\n'.encode('utf-16-le'),b'Ubuntu\n',b'\xef\xbb\xbfUbuntu\n'):
            with self.subTest(raw=raw),patch.object(watchdog.subprocess,'check_output',return_value=raw) as query:
                self.owner._running_distro()
                self.assertEqual(query.call_args.args[0][1:],['--list','--running','--quiet'])
        with patch.object(watchdog.subprocess,'check_output',return_value=b'docker-desktop\n'),self.assertRaises(ValueError):
            self.owner._running_distro()

    def test_ambiguous_release_receipt_stays_uncertain_and_failed(self):
        def respond(op,**fields):
            if op=='release':
                raise TimeoutError('PRIVATE')
            return self.respond(op,**fields)
        self.bridge.request.side_effect=respond
        report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['workload_release_state'],'requested-unconfirmed')
        self.assertEqual(report['failed_phase'],'release')

    def test_cancellation_during_cleanup_is_preserved_and_other_cleanup_still_runs(self):
        self.bridge.cleanup.side_effect=KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.execute()
        self.observer.stop.assert_called_once()
        self.assertEqual(self.owner.last_report['execution_status'],'cancelled')
        self.assertEqual(self.owner.last_report['cleanup_status'],'unconfirmed')
        self.assertTrue(self.config.claim.exists())

    def test_observer_wait_uncertainty_keeps_claim_and_invalidates_completed_cpu_run(self):
        self.observer.stop.return_value={'status':'unconfirmed','wait_receipt':False}
        report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['cleanup_status'],'unconfirmed')
        self.assertTrue(report['claim_retained'])

    def test_final_journal_failure_retains_claim_without_hiding_error(self):
        emit=self.owner._emit
        def fail(event,**fields):
            if event=='cleanup-observed':raise OSError('PRIVATE')
            return emit(event,**fields)
        with patch.object(self.owner,'_emit',side_effect=fail):report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['finalization_error_type'],'OSError')
        self.assertTrue(report['claim_retained'])
        self.assertTrue(self.owner.journal.closed)
        self.assertTrue(self.owner.claim.closed)
        self.assertNotIn('PRIVATE',json.dumps(report))

    def test_journal_open_failure_closes_claim_without_removing_existing_evidence(self):
        self.config.journal.write_text('PRIVATE')
        report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['error_type'],'FileExistsError')
        self.assertTrue(report['claim_retained'])
        self.assertTrue(self.owner.claim.closed)
        self.assertEqual(self.config.journal.read_text(),'PRIVATE')
        self.observer.start.assert_not_called()
        self.assertNotIn('PRIVATE',json.dumps(report))

    def test_one_file_close_failure_still_closes_other_handles_and_retains_claim(self):
        stream=BytesIO();self.addCleanup(stream.close)
        self.owner.error_log=Mock(wraps=stream)
        self.owner.error_log.close.side_effect=OSError('PRIVATE')
        report=self.execute()
        self.assertEqual(report['execution_status'],'failed')
        self.assertEqual(report['cleanup_status'],'unconfirmed')
        self.assertTrue(report['claim_retained'])
        self.assertTrue(self.owner.journal.closed)
        self.assertTrue(self.owner.claim.closed)
        self.assertEqual(report['file_close_errors'],{'helper_stderr':'OSError'})
        self.assertNotIn('PRIVATE',json.dumps(report))

    def test_close_cancellation_still_closes_claim_and_is_reraised(self):
        emit=self.owner._emit
        error=KeyboardInterrupt()
        def interrupt(event,**fields):
            emit(event,**fields)
            if event=='cleanup-observed':
                stream=self.owner.journal
                self.addCleanup(stream.close)
                self.owner.journal=Mock(wraps=stream)
                self.owner.journal.close.side_effect=error
        with patch.object(self.owner,'_emit',side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt) as raised:
                self.execute()
        self.assertIs(raised.exception,error)
        self.assertTrue(self.owner.claim.closed)
        report=self.owner.last_report
        self.assertTrue(report['claim_retained'])
        self.assertEqual(report['execution_status'],'cancelled')
        self.assertEqual(report['cleanup_status'],'unconfirmed')
        self.assertEqual(report['file_close_errors'],{'journal':'KeyboardInterrupt'})


if __name__=='__main__':
    unittest.main()
