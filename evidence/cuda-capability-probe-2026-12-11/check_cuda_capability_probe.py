"""CPU fake-driver controls: refuses unlisted symbols; no driver/GPU library loaded."""

import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cuda_capability_probe_2026_12_11 as probe


def fake_driver(*,count=1,supported=1,active_at=None,error_at=None):
    context_queries = 0
    def implementation(name,*args):
        nonlocal context_queries
        if name == error_at:
            return 801
        if name == 'cuDeviceGetCount': args[0]._obj.value = count
        elif name == 'cuDriverGetVersion': args[0]._obj.value = 13020
        elif name == 'cuDeviceGet': args[0]._obj.value = 0
        elif name == 'cuDeviceGetAttribute':
            assert args[1] == 102
            args[0]._obj.value = supported
        elif name == 'cuDevicePrimaryCtxGetState':
            context_queries += 1
            args[2]._obj.value = int(context_queries == active_at)
        elif name == 'cuMemGetAllocationGranularity':
            prop = args[1]._obj
            assert (prop.type,prop.location.type,prop.requestedHandleTypes,prop.allocFlags.gpuDirectRDMACapable) == (1,1,0,0)
            args[0]._obj.value = 2097152
        return 0
    # Only declared query symbols exist. Allocation/context/reset lookups would fail.
    functions = {}
    for name in probe.SIGNATURES:
        def function(*args,_name=name):
            return implementation(_name,*args)
        functions[name] = function
    return SimpleNamespace(**functions)


class CapabilityControls(unittest.TestCase):
    def test_allowlisted_queries_only_and_no_runtime_import(self):
        with patch.object(probe.c,'CDLL',side_effect=AssertionError('Must use CPU fake')):
            report = probe.query(fake_driver())
        self.assertEqual(len(report['driver_api_calls']),11)
        self.assertEqual(report['device_allocation_api_calls'],0)
        self.assertEqual(report['context_creation_or_retain_api_calls'],0)
        self.assertEqual(report['allocation_granularity'],{'minimum_bytes':2097152,'recommended_bytes':2097152})

    def test_multiple_devices_or_preexisting_context_refused(self):
        for driver in (fake_driver(count=2),fake_driver(active_at=1),fake_driver(active_at=2)):
            with self.assertRaises(probe.QueryError):
                probe.query(driver)

    def test_unsupported_vmm_is_reported_without_granularity_calls(self):
        report = probe.query(fake_driver(supported=0))
        self.assertFalse(report['vmm_attribute_102_supported'])
        self.assertEqual(report['allocation_granularity'],{})
        self.assertNotIn('cuMemGetAllocationGranularity',report['driver_api_calls'])

    def test_driver_error_preserves_only_phase_code_and_sanitises_load_error(self):
        with self.assertRaises(probe.QueryError) as caught:
            probe.query(fake_driver(error_at='cuMemGetAllocationGranularity'))
        self.assertEqual((caught.exception.phase,caught.exception.code),('cuMemGetAllocationGranularity',801))
        from contextlib import redirect_stdout
        from io import StringIO
        output = StringIO()
        with patch.object(probe.c,'CDLL',side_effect=OSError('PRIVATE path')), redirect_stdout(output):
            self.assertEqual(probe.main(),2)
        self.assertNotIn('PRIVATE',output.getvalue())
        self.assertEqual(json.loads(output.getvalue())['probe_status'],'failed')


if __name__ == '__main__':
    unittest.main(verbosity=2)
