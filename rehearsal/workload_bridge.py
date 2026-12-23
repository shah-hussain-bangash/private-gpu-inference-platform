"""Bounded one-request-at-a-time private pipe for a newly owned CPU helper."""

from collections import deque
import json
import math
import queue
import re
import subprocess
import sys
import threading
from time import monotonic

from rehearsal.evidence_json import strict_loads
from rehearsal.workload_helper import MAX_LINE


class BridgeError(Exception):
    pass


def checked_wait(timeout):
    if type(timeout) not in (int,float) or not math.isfinite(timeout) or not .1<=timeout<=10:
        raise ValueError('Invalid bounded RPC wait.')


class OwnedCpuBridge:
    def __init__(self,run_id,bundle_sha256):
        if not re.fullmatch('[0-9a-f]{32}',run_id) or not re.fullmatch('[0-9a-f]{64}',bundle_sha256):
            raise ValueError('Invalid bridge identity.')
        self.run_id,self.bundle_sha256=run_id,bundle_sha256
        self.process=None
        self.spawn_uncertain=False
        self.pending=None
        self.sequence=0
        self.messages=queue.Queue(maxsize=4)
        self.reader=None
        self.protocol_failed=False
        self.hello_confirmed=False
        self.last_cleanup=None
        self.scope_run_id=None
        self.recent=deque(maxlen=8)

    def start(self,command,stderr):
        if self.process is not None or self.spawn_uncertain:
            raise BridgeError('Helper already owned or creation uncertain.')
        self.spawn_uncertain=True
        self.process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                      stderr=stderr,bufsize=0,
                                      creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0)
        self.spawn_uncertain=False
        self.reader=threading.Thread(target=self._read,daemon=True)
        self.reader.start()

    def _read(self):
        try:
            while True:
                raw=self.process.stdout.readline(MAX_LINE+1)
                if not raw:
                    raise BridgeError('Helper stream ended.')
                if len(raw)>MAX_LINE or not raw.endswith(b'\n'):
                    raise BridgeError('Invalid helper frame.')
                message=strict_loads(raw)
                self.messages.put_nowait(message)
        except Exception:
            try:
                self.messages.put_nowait({'transport_failure':True})
            except queue.Full:
                self.protocol_failed=True

    def _receive(self,seq,op,timeout,tick=None):
        checked_wait(timeout)
        deadline=monotonic()+timeout
        while monotonic()<deadline:
            if tick is not None:
                tick()
            if self.protocol_failed:
                raise BridgeError('Helper protocol unavailable.')
            try:
                value=self.messages.get(timeout=min(.1,max(.001,deadline-monotonic())))
            except queue.Empty:
                continue
            if (not isinstance(value,dict) or type(value.get('schema_version')) is not int
                    or value.get('schema_version')!=1 or value.get('run_id')!=self.run_id
                    or type(value.get('seq')) is not int or value.get('seq')!=seq
                    or value.get('op')!=op or type(value.get('ok')) is not bool):
                self.protocol_failed=True
                raise BridgeError('Helper response identity/order mismatch.')
            self.recent.append({'seq':seq,'op':op,'ok':value['ok']})
            return value
        raise TimeoutError('Owned helper response deadline expired.')

    def hello(self,timeout=5,tick=None):
        value=self._receive(0,'hello',timeout,tick)
        if (value.get('ok') is not True or value.get('cpu_only') is not True
                or value.get('bundle_sha256')!=self.bundle_sha256
                or not isinstance(value.get('python_version'),list) or len(value['python_version'])!=3
                or any(type(x) is not int or not 0<=x<=255 for x in value['python_version'])):
            self.protocol_failed=True
            raise BridgeError('Wrong helper bundle or mode.')
        self.hello_confirmed=True
        return value

    def request(self,op,timeout=4,tick=None,**fields):
        checked_wait(timeout)
        if self.pending is not None or self.protocol_failed or self.process is None or not self.hello_confirmed or self.last_cleanup:
            raise BridgeError('No new request while a response is uncertain.')
        if op not in {'prepare','release','status','abort','exit'}:
            raise ValueError('Unsupported private CPU operation.')
        if tick is not None:
            tick()
        sequence=self.sequence+1
        request=dict(schema_version=1,run_id=self.run_id,seq=sequence,op=op)
        if set(fields)&set(request):
            raise ValueError('Reserved protocol fields.')
        request.update(fields)
        raw=json.dumps(request,allow_nan=False,separators=(',',':')).encode()+b'\n'
        if len(raw)>MAX_LINE:
            raise ValueError('Request too large.')
        self.sequence=sequence
        self.pending=(self.sequence,op)
        self.process.stdin.write(raw)
        self.process.stdin.flush()
        value=self._receive(self.sequence,op,timeout,tick)
        self._accept_scope(op,value)
        self.pending=None
        return value

    def _accept_scope(self,op,value):
        """Normal and drained responses must preserve the same owned scope."""
        scope=value.get('scope_run_id')
        if op=='prepare' and value.get('ok') is True and scope is None:
            self.protocol_failed=True
            raise BridgeError('Successful preparation requires a scope identity.')
        if op=='prepare' and scope is not None:
            if not isinstance(scope,str) or not re.fullmatch('[0-9a-f]{32}',scope):
                self.protocol_failed=True
                raise BridgeError('Invalid scope correlation identity.')
            self.scope_run_id=scope
        elif self.scope_run_id is not None and scope!=self.scope_run_id:
            self.protocol_failed=True
            raise BridgeError('Helper changed owned scope identity.')

    def cleanup(self):
        if self.last_cleanup is not None:
            return self.last_cleanup
        result={'status':'unconfirmed','remote_scope_confirmed':False,'helper_wait':False,'failures':{}}
        original_cancel=None
        def failure(role,error):
            nonlocal original_cancel
            result['status']='unconfirmed'
            result['failures'][role]=type(error).__name__
            if isinstance(error,(KeyboardInterrupt,SystemExit)) and original_cancel is None:
                original_cancel=error
        try:
            if self.process is None:
                if not self.spawn_uncertain:
                    result.update(status='confirmed',remote_scope_confirmed=True,helper_wait=True)
                return result
            if not self.hello_confirmed:
                self.hello(timeout=4)
            if self.pending is not None and not self.protocol_failed:
                value=self._receive(*self.pending,timeout=4)
                self._accept_scope(self.pending[1],value)
                self.pending=None
            aborted=self.request('abort',timeout=4)
            cleanup=aborted.get('cleanup')
            if (aborted.get('ok') is not True or not isinstance(cleanup,dict)
                    or cleanup.get('status')!='confirmed'):
                raise BridgeError('Remote scope cleanup is unconfirmed.')
            result['remote_scope_confirmed']=True
            exited=self.request('exit',timeout=4)
            if exited.get('ok') is not True or exited.get('cleanup',{}).get('status')!='confirmed':
                raise BridgeError('Remote terminal receipt unavailable.')
            self.process.stdin.close()
            self.process.wait(timeout=5)
            result['helper_wait']=True
            if self.process.returncode!=0:
                raise BridgeError('Helper exit was not successful.')
            self.reader.join(timeout=1)
            if self.reader.is_alive():
                raise BridgeError('Helper response reader did not stop.')
            self.process.stdout.close()
            result['status']='confirmed'
        except (Exception,KeyboardInterrupt,SystemExit) as error:
            failure('bridge',error)
            # Termination/wait of the launcher alone never proves remote workload cleanup.
            if self.process is not None:
                try:
                    if self.process.poll() is None:
                        self.process.terminate()
                except (Exception,KeyboardInterrupt,SystemExit) as error:
                    failure('launcher_signal',error)
                try:
                    try:
                        self.process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        self.process.kill();self.process.wait(timeout=2)
                    result['helper_wait']=True
                except (Exception,KeyboardInterrupt,SystemExit) as error:
                    failure('launcher_wait',error)
        finally:
            if self.process is not None and result['helper_wait']:
                for name,stream in [('stdin',self.process.stdin),('stdout',self.process.stdout)]:
                    try:
                        if stream is not None and not stream.closed:
                            stream.close()
                    except (Exception,KeyboardInterrupt,SystemExit) as error:
                        failure('pipe_close',error)
                        result.setdefault('pipe_close_errors',{})[name]=type(error).__name__
            if result['status']=='confirmed' and original_cancel is None:
                self.last_cleanup=result
            if original_cancel is not None:
                raise original_cancel
        return result
