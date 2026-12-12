"""CPU fake-driver allocation/cleanup controls; no actual CUDA library loaded."""

from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch

from check_cuda_capability_probe import fake_driver
import cuda_profile_probe_2026_12_11 as probe


def driver(*,create_code=0,release_code=0,minimum=2097152,active_at=None,supported=1,rdma=1,fabric=0,attribute_code=0):
    lib = fake_driver(active_at=active_at,supported=supported)
    original_attribute = lib.cuDeviceGetAttribute
    def attribute(pointer,number,device):
        if number == 102:
            return original_attribute(pointer,number,device)
        pointer._obj.value = rdma if number == 110 else fabric
        return attribute_code
    lib.cuDeviceGetAttribute = attribute
    def granularity(pointer,prop,option):
        pointer._obj.value = minimum
        return 0
    def create(pointer,size,prop,flags):
        assert size <= probe.MAX_BYTES and flags == 0
        assert (prop._obj.type,prop._obj.location.type,prop._obj.requestedHandleTypes,
                prop._obj.allocFlags.gpuDirectRDMACapable) == (1,1,0,rdma)
        pointer._obj.value = 197 if create_code == 0 else 0
        return create_code
    def release(handle):
        assert handle == 197
        return release_code
    lib.cuMemGetAllocationGranularity = granularity
    lib.cuMemCreate,lib.cuMemRelease = create,release
    return lib


class AllocationControls(unittest.TestCase):
    def test_one_granule_is_created_and_released_without_handle_disclosure(self):
        with patch.object(probe.c,'CDLL',side_effect=AssertionError('No GPU library in CPU control')):
            report = probe.run(driver())
        self.assertEqual(report['probe_status'],'completed')
        self.assertEqual((report['requested_bytes'],report['create_calls'],report['release_calls']),(2097152,1,1))
        self.assertTrue(report['release_confirmed'])
        self.assertNotIn('197',json.dumps(report))

    def test_failed_creation_does_not_release_an_invalid_handle(self):
        report = probe.run(driver(create_code=2))
        self.assertEqual(report['probe_status'],'failed')
        self.assertEqual(report['create_result_code'],2)
        self.assertEqual(report['release_calls'],0)

    def test_failed_release_is_not_retried_or_claimed_complete(self):
        report = probe.run(driver(release_code=801))
        self.assertEqual(report['probe_status'],'failed')
        self.assertEqual(report['release_calls'],1)
        self.assertFalse(report['release_confirmed'])
        self.assertEqual(report['failures']['release']['result_code'],801)

    def test_oversized_or_unsupported_granule_never_allocates(self):
        for lib in (driver(minimum=4194304),driver(supported=0)):
            report = probe.run(lib)
            self.assertEqual(report['probe_status'],'failed')
            self.assertEqual((report['create_calls'],report['release_calls']),(0,0))

    def test_unexpected_context_after_release_is_not_accepted(self):
        report = probe.run(driver(active_at=3))
        self.assertEqual(report['probe_status'],'failed')
        self.assertTrue(report['release_confirmed'])
        self.assertIn('postallocation_context',report['failures'])

    def test_unsupported_fabric_or_unknown_attribute_never_allocates(self):
        for lib in (driver(fabric=1),driver(attribute_code=801),driver(rdma=3)):
            report = probe.run(lib)
            self.assertEqual(report['probe_status'],'failed')
            self.assertEqual((report['create_calls'],report['release_calls']),(0,0))

    def test_rdma_off_is_recorded_without_changing_the_selected_flag(self):
        report = probe.run(driver(rdma=0))
        self.assertEqual(report['probe_status'],'completed')
        self.assertEqual(report['allocation_profile']['gpu_direct_rdma'],0)

    def test_load_error_is_sanitised(self):
        output = StringIO()
        with patch.object(probe.c,'CDLL',side_effect=OSError('PRIVATE path')),redirect_stdout(output):
            self.assertEqual(probe.main(),2)
        self.assertNotIn('PRIVATE',output.getvalue())


if __name__ == '__main__':
    unittest.main(verbosity=2)
