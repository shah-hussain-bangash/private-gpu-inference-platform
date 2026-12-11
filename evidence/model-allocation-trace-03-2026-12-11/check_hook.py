"""CPU proxy controls: no real library, GPU operation, model or held-out inputs."""
from contextlib import redirect_stderr
from io import StringIO
import unittest
from types import SimpleNamespace

import sitecustomize as probe


class Function:
    def __init__(self,result=2,error=None):
        self.result,self.error,self.calls = result,error,0

    def __call__(self,*args):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def fixture(result=2,error=None,emit=None,name='libcuda.so.1'):
    function,rows = Function(result,error),[]
    class Library:
        _name = name
        def __getattr__(self,name):
            setattr(self,name,function)
            return function
    module = SimpleNamespace(CDLL=Library)
    probe.install(module,emit or rows.append)
    library = Library()
    return library,function,rows


def arguments():
    prop = SimpleNamespace(type=1,requestedHandleTypes=0,location=SimpleNamespace(type=1,id=0),
        allocFlags=SimpleNamespace(compressionType=0,gpuDirectRDMACapable=0,usage=0))
    return object(),2097152,SimpleNamespace(_obj=prop),0


class Controls(unittest.TestCase):
    def test_records_failure_parameters_once_without_handle(self):
        lib,fn,rows = fixture()
        args = arguments()
        self.assertEqual(lib.cuMemCreate(*args),2)
        self.assertEqual(fn.calls,1)
        self.assertEqual(rows[1]['requested_bytes'],2097152)
        self.assertEqual(rows[2]['result_code'],2)
        self.assertNotIn('handle',rows[1])

    def test_success_and_signature_attributes_are_preserved(self):
        lib,fn,rows = fixture(0)
        observed = lib.cuMemCreate
        observed.argtypes = ['signature']
        observed.restype = int
        self.assertEqual(fn.argtypes,['signature'])
        self.assertIs(observed.restype,int)
        self.assertIs(lib.cuMemCreate,observed)
        self.assertEqual(observed(*arguments()),0)
        self.assertEqual(fn.calls,1)

    def test_original_exception_identity_is_preserved(self):
        error = RuntimeError('PRIVATE')
        lib,fn,rows = fixture(error=error)
        with self.assertRaises(RuntimeError) as caught:
            lib.cuMemCreate(*arguments())
        self.assertIs(caught.exception,error)
        self.assertNotIn('PRIVATE',str(rows))
        self.assertEqual(fn.calls,1)

    def test_logging_failure_does_not_replace_native_result(self):
        def bad(row): raise OSError('PRIVATE')
        output = StringIO()
        with redirect_stderr(output):
            lib,fn,rows = fixture(emit=bad)
            self.assertEqual(lib.cuMemCreate(*arguments()),2)
        self.assertNotIn('PRIVATE',output.getvalue())
        self.assertEqual(fn.calls,1)

    def test_unknown_parameter_shape_is_inconclusive_without_changing_call(self):
        lib,fn,rows = fixture()
        self.assertEqual(lib.cuMemCreate(1,2,3,4),2)
        self.assertEqual(rows[1]['parameter_capture'],'unavailable')
        self.assertEqual(fn.calls,1)

    def test_other_libraries_and_symbols_are_untouched(self):
        for library,symbol in (('libother.so','cuMemCreate'),('libcuda.so.1','cuMemRelease')):
            lib,fn,rows = fixture(name=library)
            self.assertIs(getattr(lib,symbol),fn)
            self.assertEqual(rows,[])

    def test_observation_cap_preserves_later_native_calls(self):
        lib,fn,rows = fixture()
        for _ in range(260):
            self.assertEqual(lib.cuMemCreate(*arguments()),2)
        self.assertEqual(fn.calls,260)
        self.assertEqual(sum(row['event']=='create_begin' for row in rows),256)
        self.assertEqual(sum(row['event']=='observation_cap_reached' for row in rows),1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
