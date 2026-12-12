"""Synthetic files only: no runtime import, GPU allocation or new model attempt."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from rehearsal.startup_diagnosis import FILES, inspect, main


SOURCE = '''raise RuntimeError("MUST NOT EXECUTE")
class _VirtualBuffer:
    def _map_chunk_at(self, offset, size):
        try:
            handle = driver.create(size, self.device_index, self.export_handle_types)
        except RuntimeError:
            torch.accelerator.empty_cache()
            handle = driver.create(size, self.device_index, self.export_handle_types)
'''
LOG = ('File "/PRIVATE/GPU-secret/extensible_tensor.py", line 8, in _map_chunk_at\n'
       'RuntimeError: GPU driver error 2: out of memory\nBearer PRIVATE-credential\n')


class StartupDiagnosisTests(unittest.TestCase):
    def fixture(self, directory, source=SOURCE, log=LOG):
        root = Path(directory)
        for name in FILES:
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source if name == FILES[0] else '# fixture\n', encoding='utf-8')
        path = root/'private.log'
        path.write_text(log, encoding='utf-8')
        return path, root

    def test_records_retry_line_and_hashes_without_executing_or_exporting_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            report = inspect(*self.fixture(directory))
        self.assertEqual(report['current_source_retry_layout'], {
            'status':'recognised', 'first_create_line':5, 'empty_cache_line':7, 'retry_create_line':8})
        self.assertTrue(report['comparison']['oom_marker_and_retry_frame_both_present'])
        self.assertEqual(len(report['current_runtime_source_sha256']), 4)
        self.assertNotIn('PRIVATE', json.dumps(report))
        self.assertNotIn('MUST NOT EXECUTE', json.dumps(report))
        self.assertEqual(report['release_decision'], 'not evaluated')

    def test_changed_retry_layout_is_unknown_not_assumed_from_function_name(self):
        with tempfile.TemporaryDirectory() as directory:
            report = inspect(*self.fixture(directory, SOURCE.replace('torch.accelerator.empty_cache()', 'other()')))
        self.assertEqual(report['current_source_retry_layout']['status'], 'unrecognised')
        self.assertFalse(report['comparison']['current_retry_line_present_in_retained_frames'])

    def test_oom_marker_alone_does_not_identify_retry_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            report = inspect(*self.fixture(directory, log='RuntimeError: GPU driver error 2: out of memory'))
        self.assertFalse(report['comparison']['oom_marker_and_retry_frame_both_present'])

    def test_repeated_tracebacks_are_markers_not_attempt_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            report = inspect(*self.fixture(directory, log=LOG*3))
        self.assertEqual(report['retained_log_observations'], {
            'driver_oom_marker_count':3, 'allocator_frame_lines':[8]})
        self.assertEqual(report['ultimate_allocation_cause'], 'unresolved')

    def test_missing_or_invalid_source_is_sanitised(self):
        for kind in ('missing', 'syntax'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                log, root = self.fixture(directory)
                if kind == 'missing':
                    (root/FILES[0]).unlink()
                else:
                    (root/FILES[0]).write_text('PRIVATE invalid syntax !', encoding='utf-8')
                output = StringIO()
                with redirect_stdout(output):
                    code = main(['--log', str(log), '--runtime-root', str(root)])
                self.assertEqual(code, 2)
                self.assertNotIn('PRIVATE', output.getvalue())
                self.assertNotIn(directory, output.getvalue())

    def test_oversized_log_is_rejected_before_reading_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'private.log'
            path.write_bytes(b'x'*(8*1024*1024+1))
            with self.assertRaises(ValueError):
                inspect(path, Path(directory)/'does-not-exist')


if __name__ == '__main__':
    unittest.main()
