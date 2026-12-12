"""One RDMA-conditional minimum-granule control; no model or installed runtime import."""

import json

from cuda_capability_probe_2026_12_11 import AllocationProperties, QueryError, c, query


MAX_BYTES = 2 * 1024 * 1024


def run(lib=None):
    if lib is None:
        lib = c.CDLL('libcuda.so.1')
    metadata = query(lib)
    create,release = lib.cuMemCreate,lib.cuMemRelease
    create.argtypes = [c.POINTER(c.c_ulonglong),c.c_size_t,c.POINTER(AllocationProperties),c.c_ulonglong]
    create.restype = c.c_int
    release.argtypes,release.restype = [c.c_ulonglong],c.c_int
    report = {'schema_version':1,'scope':'one physical allocation handle create/release; no model or memory mapping',
              'probe_status':'failed','preallocation_metadata':metadata,'maximum_requested_bytes':MAX_BYTES,
              'requested_bytes':None,'create_calls':0,'create_result_code':None,
              'release_calls':0,'release_result_code':None,'release_confirmed':False,
              'additional_driver_api_calls':[],
              'context_creation_or_retain_api_calls':0,'mapping_or_export_api_calls':0,
              'release_decision':'not evaluated','failures':{}}
    handle,owned = c.c_ulonglong(),False
    phase = 'allocation-budget'
    try:
        size = metadata['allocation_granularity'].get('minimum_bytes')
        if not metadata['vmm_attribute_102_supported'] or type(size) is not int or not 0 < size <= MAX_BYTES:
            raise QueryError('allocation-budget')
        # Query the two capability attributes used by the inspected CUDA allocator.
        attributes = {}
        for number,name in ((110,'rdma'),(128,'fabric')):
            phase = 'attribute-' + name
            value = c.c_int()
            report['additional_driver_api_calls'].append('cuDeviceGetAttribute')
            code = int(lib.cuDeviceGetAttribute(c.byref(value),number,0))
            attributes[name] = {'number':number,'result_code':code,'value':value.value if code == 0 else None}
            report['profile_attributes'] = attributes
            # Unlike runtime fallbacks, query failure is inconclusive: do not allocate.
            if code != 0 or value.value not in (0,1):
                raise QueryError(phase,code)
        if attributes['fabric']['value'] != 0:
            raise QueryError('fabric-profile-needs-separate-review')
        prop = AllocationProperties()
        prop.type,prop.location.type,prop.location.id = 1,1,0
        prop.allocFlags.gpuDirectRDMACapable = attributes['rdma']['value']
        report['allocation_profile'] = {'type':1,'location_type':1,'device_ordinal':0,
            'handle_types':0,'compression':0,'gpu_direct_rdma':attributes['rdma']['value'],
            'usage':0,'cuMemCreate_flags':0}
        phase = 'profile-granularity'
        minimum = c.c_size_t()
        report['additional_driver_api_calls'].append('cuMemGetAllocationGranularity')
        code = int(lib.cuMemGetAllocationGranularity(c.byref(minimum),c.byref(prop),0))
        report['profile_minimum_granularity'] = {'result_code':code,'bytes':minimum.value if code == 0 else None}
        if code != 0:
            raise QueryError(phase,code)
        size = minimum.value
        if not 0 < size <= MAX_BYTES:
            raise QueryError('profile-allocation-budget')
        report['requested_bytes'] = size
        phase = 'cuMemCreate'
        report['create_calls'] += 1
        report['additional_driver_api_calls'].append('cuMemCreate')
        result = int(create(c.byref(handle),size,c.byref(prop),0))
        report['create_result_code'] = result
        if result != 0:
            raise QueryError(phase,result)
        owned = True
    except Exception as error:
        report['failures']['allocation'] = {'phase':error.phase if isinstance(error,QueryError) else phase,
                                            'type':type(error).__name__,
                                            'result_code':error.code if isinstance(error,QueryError) else None}
    finally:
        if owned:
            try:
                report['release_calls'] += 1
                report['additional_driver_api_calls'].append('cuMemRelease')
                result = int(release(handle.value))
                report['release_result_code'] = result
                report['release_confirmed'] = result == 0
                if result != 0:
                    raise QueryError('cuMemRelease',result)
            except Exception as error:
                report['failures']['release'] = {'phase':'cuMemRelease','type':type(error).__name__,
                                                 'result_code':error.code if isinstance(error,QueryError) else None}
    try:
        current,flags,active = c.c_void_p(),c.c_uint(),c.c_int()
        report['additional_driver_api_calls'].append('cuCtxGetCurrent')
        result = int(lib.cuCtxGetCurrent(c.byref(current)))
        if result != 0:
            raise QueryError('cuCtxGetCurrent',result)
        report['additional_driver_api_calls'].append('cuDevicePrimaryCtxGetState')
        result = int(lib.cuDevicePrimaryCtxGetState(0,c.byref(flags),c.byref(active)))
        if result != 0:
            raise QueryError('cuDevicePrimaryCtxGetState',result)
        report['postallocation_context'] = {'current_context_present':bool(current.value),
                                             'primary_context_active':bool(active.value)}
        if any(report['postallocation_context'].values()):
            raise QueryError('unexpected-postallocation-context')
    except Exception as error:
        report['failures']['postallocation_context'] = {
            'phase':error.phase if isinstance(error,QueryError) else 'context-query',
            'type':type(error).__name__,'result_code':error.code if isinstance(error,QueryError) else None}
    if not report['failures'] and report['create_result_code'] == 0 and report['release_confirmed']:
        report['probe_status'] = 'completed'
    report['limits'] = [
        'At most one minimum-granule request, capped at 2 MiB, with pinned-device zero-handle/compression/usage profile with RDMA flag from attribute 110, requiring attribute 128 false.',
        'No reserve/map/access/kernel/model API is called; memory contents and inference are not tested.',
        'Current conditional profile is not the historically failed worker flags/size, model state or allocator pressure.',
        'Release success is an API result, not independent device-wide resource/exclusivity proof.',
        'Vendor internals are not traced; no automatic retry or reset is performed.'
    ]
    return report


def main():
    try:
        report = run()
    except Exception as error:
        report = {'schema_version':1,'probe_status':'failed','release_decision':'not evaluated',
                  'failure':{'type':type(error).__name__,
                             'phase':error.phase if isinstance(error,QueryError) else 'load-or-preflight',
                             'result_code':error.code if isinstance(error,QueryError) else None}}
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report['probe_status'] == 'completed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
