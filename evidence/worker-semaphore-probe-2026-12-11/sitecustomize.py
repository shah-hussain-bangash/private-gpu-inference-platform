"""Opt-in observation wrappers for newly owned diagnostic children only."""
import hashlib
import json
import os
import sys
import time

_directory = os.environ.get('OWNED_SEMAPHORE_TRACE_DIR')
if _directory and os.path.isdir(_directory):
    import multiprocessing.resource_tracker as _tracker

    def _visible(name):
        if isinstance(name,str) and name.startswith('/') and '/' not in name[1:]:
            return os.path.exists('/dev/shm/sem.'+name[1:])
        return None

    def _emit(kind,name=None,rtype=None,error=None):
        try:
            frames = []
            frame = sys._getframe(1)
            while frame is not None and len(frames) < 12:
                module = frame.f_globals.get('__name__','unknown')
                if module != 'sitecustomize':
                    frames.append({'module':str(module),'function':frame.f_code.co_name,'line':frame.f_lineno})
                frame = frame.f_back
            row = {'kind':kind,'pid':os.getpid(),'at_ns':time.monotonic_ns(),'resource_type':rtype,
                'resource_sha256':hashlib.sha256(name.encode()).hexdigest() if isinstance(name,str) else None,
                'visible_named_semaphore':_visible(name) if rtype == 'semaphore' else None,
                'stack':frames,'error_type':type(error).__name__ if error is not None else None}
            fd = os.open(os.path.join(_directory,str(os.getpid())+'.jsonl'),
                os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
            try:
                os.write(fd,(json.dumps(row,separators=(',',':'))+'\n').encode())
            finally:
                os.close(fd)
        except Exception:
            pass  # Observation failure must not replace the original operation.

    _register = _tracker.register
    _unregister = _tracker.unregister
    _cleanup = _tracker._CLEANUP_FUNCS.get('semaphore')

    def _observed_register(name,rtype):
        try:
            result = _register(name,rtype)
        except BaseException as error:
            if rtype == 'semaphore': _emit('register_error',name,rtype,error)
            raise
        if rtype == 'semaphore': _emit('register_sent',name,rtype)
        return result

    def _observed_unregister(name,rtype):
        try:
            result = _unregister(name,rtype)
        except BaseException as error:
            if rtype == 'semaphore': _emit('unregister_error',name,rtype,error)
            raise
        if rtype == 'semaphore': _emit('unregister_sent',name,rtype)
        return result

    def _observed_cleanup(name):
        _emit('tracker_cleanup_before',name,'semaphore')
        try:
            result = _cleanup(name)
        except BaseException as error:
            _emit('tracker_cleanup_error',name,'semaphore',error)
            raise
        _emit('tracker_cleanup_returned',name,'semaphore')
        return result

    _tracker.register = _observed_register
    _tracker.unregister = _observed_unregister
    if _cleanup is not None:
        _tracker._CLEANUP_FUNCS['semaphore'] = _observed_cleanup
    _emit('hook_loaded')
