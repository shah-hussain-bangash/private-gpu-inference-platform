"""CPU/fake-native controls; the real Windows observations are retained separately."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from rehearsal import windows_host_monitor as monitor


def memory(headroom=2*monitor.MIB):
    return {'commit_limit_bytes':10*monitor.MIB,'commit_charge_bytes':10*monitor.MIB-headroom,
            'physical_total_bytes':20*monitor.MIB,'physical_available_bytes':monitor.MIB}


class MonitorTests(unittest.TestCase):
    def observe(self,sampler,**kwargs):
        stream = StringIO()
        code = monitor.observe(stream,samples=kwargs.pop('samples',3),interval=1,
            minimum_headroom_mib=1,sampler=sampler,sleep=lambda _:None,
            write=lambda output,row:output.write(json.dumps(row)+'\n'),**kwargs)
        return code,[json.loads(line) for line in stream.getvalue().splitlines()]

    def inspect(self,rows,tail=''):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'journal.jsonl'
            path.write_text(''.join(json.dumps(row)+'\n' for row in rows)+tail,encoding='utf-8')
            return monitor.inspect_journal(path)

    def test_completed_observation_has_no_workload_or_release_authority(self):
        code,rows = self.observe(lambda:memory(monitor.MIB))
        self.assertEqual(code,0)
        self.assertEqual(self.inspect(rows)['sample_count'],3)
        self.assertEqual(rows[-1]['workload_authority'],'none')
        self.assertEqual(rows[-1]['release_decision'],'not evaluated')

    def test_breach_stops_observation_without_later_queries_or_sleeps(self):
        sampler = unittest.mock.Mock(return_value=memory(0))
        sleeper = unittest.mock.Mock()
        stream = StringIO()
        code = monitor.observe(stream,samples=3,interval=1,minimum_headroom_mib=1,
            sampler=sampler,sleep=sleeper,write=lambda output,row:output.write(json.dumps(row)+'\n'))
        self.assertEqual(code,1)
        sampler.assert_called_once()
        sleeper.assert_not_called()
        rows = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual(self.inspect(rows)['terminal_outcome'],'headroom-breach')

    def test_measurement_failure_is_sanitised_and_not_completion(self):
        sampler = unittest.mock.Mock(side_effect=[memory(),OSError('/PRIVATE/token')])
        code,rows = self.observe(sampler)
        self.assertEqual(code,2)
        self.assertEqual(self.inspect(rows)['terminal_outcome'],'measurement-failed')
        self.assertNotIn('PRIVATE',json.dumps(rows))

    def test_query_cancellation_retains_prefix_and_cancelled_terminal(self):
        code,rows = self.observe(unittest.mock.Mock(side_effect=[memory(),KeyboardInterrupt()]))
        self.assertEqual(code,130)
        self.assertEqual(self.inspect(rows)['terminal_outcome'],'cancelled')

    def test_persistence_failure_stops_queries_without_claiming_terminal(self):
        retained = []
        sampler = unittest.mock.Mock(return_value=memory())
        def write(stream,row):
            if row['event']=='sample':
                raise OSError('disk fixture')
            retained.append(row)
        with self.assertRaises(OSError):
            monitor.observe(None,samples=3,interval=1,minimum_headroom_mib=1,
                sampler=sampler,sleep=lambda _:None,write=write)
        sampler.assert_called_once()
        self.assertEqual(self.inspect(retained)['observation_status'],'incomplete')

    def test_flush_and_fsync_are_requested_per_record(self):
        stream = unittest.mock.Mock()
        stream.fileno.return_value = 12
        with patch.object(monitor.os,'fsync') as sync:
            monitor.persist(stream,{'event':'sample'})
        stream.flush.assert_called_once()
        sync.assert_called_once_with(12)
        self.assertTrue(stream.write.call_args.args[0].endswith('\n'))

    def test_abrupt_prefix_and_torn_final_record_remain_incomplete(self):
        _,rows = self.observe(lambda:memory())
        for tail in ('','{"event":"sample"'):
            result = self.inspect(rows[:2],tail)
            self.assertEqual(result['observation_status'],'incomplete')
            self.assertEqual(result['sample_count'],1)
            self.assertIsNone(result['terminal_outcome'])

    def test_reader_rejects_counter_forgery_order_and_nonfinite_rows(self):
        _,original = self.observe(lambda:memory())
        for change in ('derived','count','sequence','extra','nonfinite'):
            rows = json.loads(json.dumps(original))
            if change=='derived': rows[1]['memory']['remaining_commit_bytes'] = 1
            if change=='count': rows[-1]['samples_written'] = 900
            if change=='sequence': rows[1]['sample_index'] = 2
            if change=='extra': rows.append(rows[1])
            if change=='nonfinite': rows[1]['memory']['commit_charge_bytes'] = float('nan')
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.inspect(rows)

    def test_invalid_config_fails_before_any_sample(self):
        for samples,interval,floor in ((0,1,1),(2,float('nan'),1),(2,float('inf'),1),(3600,60,1),(1,1,0),(True,1,1)):
            sampler = unittest.mock.Mock()
            with self.subTest(samples=samples,interval=interval),self.assertRaises(ValueError):
                monitor.observe(None,samples=samples,interval=interval,minimum_headroom_mib=floor,sampler=sampler)
            sampler.assert_not_called()

    def test_invalid_measurement_is_failure_not_usable_capacity(self):
        for values in (memory(-1),dict(memory(),commit_charge_bytes=True),dict(memory(),physical_available_bytes=100*monitor.MIB)):
            code,rows = self.observe(lambda:values)
            self.assertEqual(code,2)
            self.assertEqual(self.inspect(rows)['sample_count'],0)

    def test_native_adapter_converts_pages_and_preserves_failure(self):
        def query(pointer,size):
            self.assertEqual(size,104)
            info = pointer._obj
            info.CommitLimit,info.CommitTotal = 100,60
            info.PhysicalTotal,info.PhysicalAvailable,info.PageSize = 200,50,4096
            return 1
        fake = SimpleNamespace(GetPerformanceInfo=query)
        with patch.object(monitor.sys,'platform','win32'),patch.object(monitor.c,'WinDLL',create=True,return_value=fake) as loader:
            self.assertEqual(monitor.sample_windows()['remaining_commit_bytes'],40*4096)
            self.assertEqual(loader.call_args.kwargs['winmode'],0x800)
            fake.GetPerformanceInfo = lambda *args:0
            with self.assertRaises(OSError): monitor.sample_windows()

    def test_cli_refuses_existing_file_and_checkout_storage(self):
        with tempfile.TemporaryDirectory() as directory,redirect_stderr(StringIO()),redirect_stdout(StringIO()):
            path = Path(directory)/'existing.jsonl'
            path.write_text('KEEP')
            self.assertEqual(monitor.main(['--output',str(path),'--minimum-headroom-mib','1']),2)
            self.assertEqual(path.read_text(),'KEEP')
            with patch.object(monitor,'SOURCE_ROOT',Path(directory)):
                self.assertEqual(monitor.main(['--output',str(Path(directory)/'new.jsonl'),'--minimum-headroom-mib','1']),2)
            self.assertFalse((Path(directory)/'new.jsonl').exists())


if __name__ == '__main__':
    unittest.main()
