"""Simulated helper CLI faults plus a Linux-only child-process check; no workload/cgroup."""
from contextlib import ExitStack
from io import BytesIO
import json
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from rehearsal import workload_helper as helper

RUN='a'*32
DIGEST='b'*64


class HelperFinalizationTests(unittest.TestCase):
    def setUp(self):
        self.session=Mock(seq=0)
        self.session.clean.return_value={'status':'confirmed'}
        self.session.dispatch.return_value=dict(schema_version=1,run_id=RUN,seq=1,op='exit',ok=True,
                                                cleanup={'status':'confirmed'},scope_run_id=None)
        self.stdin=SimpleNamespace(buffer=BytesIO(),fileno=lambda:0)
        self.selector=Mock(return_value=([self.stdin.buffer],[],[]))
        self.frames=[]
        self.writer=Mock(side_effect=self.frames.append)

    def invoke(self):
        request=json.dumps(dict(schema_version=1,run_id=RUN,seq=1,op='exit')).encode()+b'\n'
        with ExitStack() as stack:
            for target,name,value in [(helper.sys,'platform','linux'),(helper.sys,'stdin',self.stdin)]:
                stack.enter_context(patch.object(target,name,value))
            stack.enter_context(patch.object(helper,'bundle_digest',return_value=DIGEST))
            stack.enter_context(patch.object(helper,'CpuSession',return_value=self.session))
            stack.enter_context(patch.object(helper.signal,'signal'))
            stack.enter_context(patch.object(helper.select,'select',self.selector))
            stack.enter_context(patch('os.read',return_value=request))
            stack.enter_context(patch.object(helper,'write_response',self.writer))
            try:
                return helper.main(['--run-id',RUN,'--bundle-sha256',DIGEST])
            except (Exception,KeyboardInterrupt,SystemExit) as error:
                self.fail('Helper CLI leaked finalization exception: '+type(error).__name__)

    def test_cleanup_error_is_reported_without_masking_primary_failure(self):
        self.selector.side_effect=ValueError('PRIVATE')
        self.session.clean.side_effect=OSError('PRIVATE')
        self.assertEqual(self.invoke(),2)
        self.assertEqual(self.frames[-1]['phase'],'cleanup')
        self.assertEqual(self.frames[-1]['error_type'],'OSError')
        self.assertEqual(self.frames[-1]['primary_error_type'],'ValueError')
        self.assertEqual(self.frames[-1]['cleanup']['status'],'unconfirmed')
        self.assertNotIn('PRIVATE',json.dumps(self.frames))

    def test_unconfirmed_final_cleanup_cannot_leave_zero_exit_code(self):
        self.session.clean.return_value={'status':'unconfirmed'}
        self.assertEqual(self.invoke(),2)
        self.assertEqual(self.frames[-1]['phase'],'cleanup')
        self.assertEqual(self.frames[-1]['cleanup']['status'],'unconfirmed')

    def test_final_cleanup_cancellation_is_nonzero_and_sanitized(self):
        self.session.clean.side_effect=KeyboardInterrupt('PRIVATE')
        self.assertEqual(self.invoke(),2)
        self.assertEqual(self.frames[-1]['phase'],'cleanup')
        self.assertEqual(self.frames[-1]['error_type'],'UnexpectedError')
        self.assertNotIn('PRIVATE',json.dumps(self.frames))

    def test_interrupted_failure_report_cannot_skip_final_cleanup(self):
        self.selector.side_effect=ValueError('PRIVATE')
        def write(frame):
            if frame['op']=='failed':
                raise KeyboardInterrupt('PRIVATE')
            self.frames.append(frame)
        self.writer.side_effect=write
        self.assertEqual(self.invoke(),2)
        self.session.clean.assert_called_once()
        self.assertNotIn('PRIVATE',json.dumps(self.frames))

    def test_normal_exit_with_confirmed_final_cleanup_keeps_zero(self):
        self.assertEqual(self.invoke(),0)
        self.assertEqual([row['op'] for row in self.frames],['hello','exit'])
        self.session.clean.assert_called_once()

    def test_eof_keeps_nonzero_even_when_cleanup_is_confirmed(self):
        self.selector.return_value=([],[],[])
        self.assertEqual(self.invoke(),2)
        self.assertEqual(self.frames[-1]['op'],'lease-ended')
        self.assertEqual(self.session.clean.call_count,2)


@unittest.skipUnless(sys.platform=='linux','Native Linux helper fault check; no owner/workload is created.')
class NativeHelperFinalizationTests(unittest.TestCase):
    def test_cleanup_fault_exits_two_without_private_traceback(self):
        script='''
from rehearsal import workload_helper as helper
class FaultyCleanup(helper.CpuSession):
    def clean(self):
        raise OSError('PRIVATE')
helper.CpuSession=FaultyCleanup
raise SystemExit(helper.main(['--run-id','a'*32,'--bundle-sha256',helper.bundle_digest()]))
'''
        result=subprocess.run([sys.executable,'-E','-s','-c',script],input=b'',
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=helper.ROOT,timeout=5)
        self.assertEqual(result.returncode,2)
        self.assertEqual(result.stderr,b'')
        frames=[json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(frames[-1]['phase'],'cleanup')
        self.assertEqual(frames[-1]['error_type'],'OSError')
        self.assertEqual(frames[-1]['primary_error_type'],'OSError')
        self.assertEqual(frames[-1]['cleanup']['status'],'unconfirmed')
        self.assertNotIn(b'PRIVATE',result.stdout)


if __name__=='__main__':
    unittest.main()
