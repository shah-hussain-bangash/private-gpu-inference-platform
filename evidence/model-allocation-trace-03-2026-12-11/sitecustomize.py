"""Opt-in cuMemCreate observation for newly owned diagnostic Python children only."""
import ctypes
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns


def install(module, emit):
    original = module.CDLL.__getattr__

    def send(row):
        try:
            emit(row)
        except Exception:
            # Never replace native behavior with a logging failure.
            print('Allocation trace write failed.',file=sys.stderr,flush=True)

    class Observed:
        def __init__(self, function):
            object.__setattr__(self,'function',function)
            object.__setattr__(self,'count',0)

        def __getattr__(self,name):
            return getattr(self.function,name)

        def __setattr__(self,name,value):
            if name in ('function','count'):
                object.__setattr__(self,name,value)
            else:
                setattr(self.function,name,value)

        def __call__(self,*args):
            self.count += 1
            number = self.count
            traced = number <= 256
            if number == 257:
                send({'event':'observation_cap_reached','maximum_traced_calls':256})
            row = {'event':'create_begin','call':number,'at_ns':monotonic_ns()}
            if traced:
                try:
                    prop = args[2]._obj
                    row['requested_bytes'] = int(getattr(args[1],'value',args[1]))
                    row['flags'] = int(getattr(args[3],'value',args[3]))
                    row['properties'] = {
                        'type':int(prop.type),'handle_types':int(prop.requestedHandleTypes),
                        'location_type':int(prop.location.type),'device_ordinal':int(prop.location.id),
                        'compression':int(prop.allocFlags.compressionType),
                        'gpu_direct_rdma':int(prop.allocFlags.gpuDirectRDMACapable),
                        'usage':int(prop.allocFlags.usage)}
                    row['parameter_capture'] = 'complete'
                except Exception:
                    row['parameter_capture'] = 'unavailable'
                send(row)
            try:
                result = self.function(*args)
            except BaseException as error:
                if traced:
                    send({'event':'create_exception','call':number,'type':type(error).__name__,'at_ns':monotonic_ns()})
                raise
            if traced:
                send({'event':'create_return','call':number,'result_code':int(result),'at_ns':monotonic_ns()})
            return result

    def observed_getattr(library,name):
        result = original(library,name)
        if name == 'cuMemCreate' and Path(str(library._name)).name.startswith('libcuda.so'):
            result = Observed(result)
            # ctypes caches symbols; preserve that behavior with our transparent proxy.
            setattr(library,name,result)
            send({'event':'symbol_wrapped','symbol':'cuMemCreate'})
        return result

    module.CDLL.__getattr__ = observed_getattr


directory = os.environ.get('OWNED_ALLOCATION_TRACE_DIR')
if directory and Path(directory).is_dir():
    def emit(row):
        raw = (json.dumps(row,separators=(',',':'),allow_nan=False)+'\n').encode()
        fd = os.open(str(Path(directory)/(str(os.getpid())+'.jsonl')),
                     os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
        try:
            if os.write(fd,raw) != len(raw):
                raise OSError('Incomplete diagnostic event write.')
        finally:
            os.close(fd)
    install(ctypes,emit)
    emit({'event':'hook_loaded','maximum_traced_calls_per_symbol':256})
