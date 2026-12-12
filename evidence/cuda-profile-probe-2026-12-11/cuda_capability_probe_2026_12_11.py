"""Query-only CUDA diagnostic; no context retain/create, allocations, imports of GPU runtimes or model calls."""

import ctypes as c
import json
import sys


class Location(c.Structure):
    _fields_ = [('type',c.c_int),('id',c.c_int)]


class AllocationFlags(c.Structure):
    _fields_ = [('compressionType',c.c_ubyte),('gpuDirectRDMACapable',c.c_ubyte),
                ('usage',c.c_ushort),('reserved',c.c_ubyte*4)]


class AllocationProperties(c.Structure):
    _fields_ = [('type',c.c_int),('requestedHandleTypes',c.c_int),('location',Location),
                ('win32HandleMetaData',c.c_void_p),('allocFlags',AllocationFlags)]


SIGNATURES = {
    'cuInit':[c.c_uint],
    'cuDriverGetVersion':[c.POINTER(c.c_int)],
    'cuDeviceGetCount':[c.POINTER(c.c_int)],
    'cuDeviceGet':[c.POINTER(c.c_int),c.c_int],
    'cuCtxGetCurrent':[c.POINTER(c.c_void_p)],
    'cuDevicePrimaryCtxGetState':[c.c_int,c.POINTER(c.c_uint),c.POINTER(c.c_int)],
    'cuDeviceGetAttribute':[c.POINTER(c.c_int),c.c_int,c.c_int],
    'cuMemGetAllocationGranularity':[c.POINTER(c.c_size_t),c.POINTER(AllocationProperties),c.c_int]
}


class QueryError(Exception):
    def __init__(self,phase,code=None):
        self.phase,self.code = phase,code


def query(lib=None):
    if sys.platform != 'linux' or c.sizeof(c.c_void_p) != 8 or c.sizeof(AllocationProperties) != 32:
        raise QueryError('platform-abi')
    if lib is None:
        lib = c.CDLL('libcuda.so.1')
    functions = {}
    for name,signature in SIGNATURES.items():
        function = getattr(lib,name)
        function.argtypes,function.restype = signature,c.c_int
        functions[name] = function
    calls = []

    def call(name,*args):
        calls.append(name)
        result = functions[name](*args)
        if result != 0:
            raise QueryError(name,int(result))

    def state(device):
        context,flags,active = c.c_void_p(),c.c_uint(),c.c_int()
        call('cuCtxGetCurrent',c.byref(context))
        call('cuDevicePrimaryCtxGetState',device,c.byref(flags),c.byref(active))
        return {'current_context_present':bool(context.value),'primary_context_active':bool(active.value)}

    call('cuInit',0)
    count,version,device = c.c_int(),c.c_int(),c.c_int()
    call('cuDeviceGetCount',c.byref(count))
    if count.value != 1:
        raise QueryError('single-device-inventory')
    call('cuDriverGetVersion',c.byref(version))
    call('cuDeviceGet',c.byref(device),0)
    before = state(device.value)
    if any(before.values()):
        raise QueryError('unexpected-context-before')
    supported = c.c_int()
    call('cuDeviceGetAttribute',c.byref(supported),102,device.value)
    if supported.value not in (0,1):
        raise QueryError('invalid-vmm-attribute')
    # Explicit query profile; not a claim about the failed worker's actual flags.
    prop = AllocationProperties()
    prop.type,prop.location.type,prop.location.id = 1,1,device.value
    granularity = {}
    if supported.value:
        for option,name in ((0,'minimum_bytes'),(1,'recommended_bytes')):
            value = c.c_size_t()
            call('cuMemGetAllocationGranularity',c.byref(value),c.byref(prop),option)
            if value.value == 0:
                raise QueryError('invalid-granularity')
            granularity[name] = value.value
    after = state(device.value)
    if any(after.values()):
        raise QueryError('unexpected-context-after')
    return {'schema_version':1,'scope':'query-only current driver capability; no inference or allocation test',
            'probe_status':'completed','device_count':count.value,'driver_api_version_encoded':version.value,
            'vmm_attribute_102_supported':bool(supported.value),
            'allocation_query_profile':{'type':'pinned','location':'device','handle_types':0,
                                        'compression':0,'gpu_direct_rdma':0,'usage':0},
            'allocation_granularity':granularity,'process_context_before':before,'process_context_after':after,
            'driver_api_calls':calls,'context_creation_or_retain_api_calls':0,'device_allocation_api_calls':0,
            'release_decision':'not evaluated',
            'limits':['Capability/granularity are not allocatable capacity or a successful cuMemCreate test.',
                      'Current process snapshots do not establish GPU exclusivity or other-process context state.',
                      'The failed worker allocation size/flags and historical allocator state remain unknown.',
                      'No context-create/retain, allocation/map, reset, model request or runtime setting change is performed.',
                      'Vendor initialization internals are not traced; only the listed public API calls are recorded.']}


def main():
    try:
        report = query()
    except Exception as error:
        report = {'schema_version':1,'probe_status':'failed','release_decision':'not evaluated',
                  'failure':{'type':type(error).__name__,
                             'phase':error.phase if isinstance(error,QueryError) else 'driver-load-or-query',
                             'result_code':error.code if isinstance(error,QueryError) else None}}
        print(json.dumps(report))
        return 2
    print(json.dumps(report,indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
