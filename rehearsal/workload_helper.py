"""Bounded private-pipe CPU-only helper; no model command, network listener or PID adoption."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import select
import signal
import sys
from time import monotonic

from rehearsal.cgroup_workload import OwnedCgroupWorkload
from rehearsal.cpu_fixture import TASKS, command
from rehearsal.evidence_json import strict_loads


ROOT = Path(__file__).resolve().parents[1]
MAX_LINE = 4096
ERRORS = {'ValueError','OSError','FileNotFoundError','PermissionError','TimeoutError',
          'RuntimeError','FileExistsError','BrokenPipeError'}
BUNDLE_FILES = ('rehearsal/workload_helper.py','rehearsal/cgroup_workload.py','rehearsal/cpu_fixture.py',
                'rehearsal/evidence_json.py','rehearsal/report_store.py')


def bundle_digest():
    rows = [(name,sha256((ROOT/name).read_bytes()).hexdigest()) for name in BUNDLE_FILES]
    return sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()


def category(error):
    return type(error).__name__ if type(error).__name__ in ERRORS else 'UnexpectedError'


class CpuSession:
    def __init__(self,run_id):
        if not isinstance(run_id,str) or not re.fullmatch('[0-9a-f]{32}',run_id):
            raise ValueError('Invalid session identity.')
        self.run_id = run_id
        self.seq = 0
        self.owner = None
        self.failed = False
        self.cleanup = None
        self.cleanup_started = False
        self.task = None

    def clean(self):
        # Cleanup is terminal for new preparation/release, including failed or interrupted cleanup.
        self.cleanup_started = True
        if self.cleanup and self.cleanup['status']=='confirmed':
            return self.cleanup
        if self.owner is None or self.owner.state=='new':
            self.cleanup = {'status':'confirmed','no_workload_created':True}
        else:
            self.cleanup = self.owner.abort(wait_seconds=1)
        return self.cleanup

    def dispatch(self,request):
        if (not isinstance(request,dict) or type(request.get('schema_version')) is not int or request.get('schema_version')!=1
                or request.get('run_id')!=self.run_id or type(request.get('seq')) is not int
                or request['seq']!=self.seq+1 or not isinstance(request.get('op'),str)
                or request.get('op') not in {'prepare','release','status','abort','exit'}):
            raise ValueError('Invalid private protocol request.')
        self.seq = request['seq']
        op = request['op']
        result = dict(schema_version=1,run_id=self.run_id,seq=self.seq,op=op,ok=False)
        try:
            base = {'schema_version','run_id','seq','op'}
            if op=='prepare':
                if set(request)!=base|{'task','duration_seconds','memory_bytes','pids','parent','claim','journal'}:
                    raise ValueError('Unsupported preparation fields.')
                task = request['task']
                if (not isinstance(task,str) or task not in TASKS or type(request['duration_seconds']) is not int
                        or not (2 if task=='cpu-descendant-v1' else 1)<=request['duration_seconds']<=30
                        or self.owner is not None or self.failed or self.cleanup_started):
                    raise ValueError('Only one fixed bounded CPU fixture is supported.')
                if (type(request['memory_bytes']) is not int or not 64*1024**2<=request['memory_bytes']<=2*1024**3
                        or type(request['pids']) is not int or not 2<=request['pids']<=32):
                    raise ValueError('Invalid CPU fixture limits.')
                self.owner = OwnedCgroupWorkload(request['parent'],request['claim'],request['journal'])
                self.task = task
                self.owner.prepare(command(task,request['duration_seconds'],self.owner.run_id),
                                   memory_bytes=request['memory_bytes'],pids=request['pids'],handshake_seconds=2)
                self.owner._emit('helper-bound',helper_run_id=self.run_id)
            else:
                if set(request)!=base:
                    raise ValueError('Unexpected protocol fields.')
                if op=='release':
                    if self.failed or self.owner is None or self.cleanup_started:
                        raise ValueError('Preparation required before cleanup starts.')
                    self.owner.release()
                elif op in {'abort','exit'}:
                    result['cleanup'] = self.clean()
                elif self.owner is not None:
                    result['child_exited'] = self.owner.process is not None and self.owner.process.poll() is not None
                    result['child_returncode'] = self.owner.process.returncode if result['child_exited'] else None
                    result['scope_populated'] = self.owner.populated()
                    if self.task=='cpu-descendant-v1' and result['child_exited'] and result['child_returncode']==0:
                        with self.owner.log_path.open('rb') as log:
                            raw = log.read(513)
                        expected = dict(task=self.task,scope_run_id=self.owner.run_id,session_changed=True)
                        receipt = strict_loads(raw) if len(raw)<=512 else None
                        if (not isinstance(receipt,dict) or receipt!=expected
                                or type(receipt.get('session_changed')) is not bool):
                            raise ValueError('Unconfirmed descendant session receipt.')
                        result['descendant_session_confirmed'] = True
            result['ok'] = True
        except Exception as error:
            self.failed = True
            result['error_type'] = category(error)
        result['state'] = self.owner.state if self.owner is not None else 'none'
        result['scope_run_id'] = self.owner.run_id if self.owner is not None else None
        return result


def write_response(value):
    raw = json.dumps(value,allow_nan=False,separators=(',',':')).encode()+b'\n'
    if len(raw)>MAX_LINE:
        raise ValueError('Oversized helper response.')
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def _serve(session,args):
    write_response(dict(schema_version=1,run_id=args.run_id,seq=0,op='hello',ok=True,
                        cpu_only=True,bundle_sha256=args.bundle_sha256,python_version=list(sys.version_info[:3])))
    deadline=monotonic()+45
    # Unbuffered reads prevent buffered pipelined bytes from bypassing select/lease checks.
    pending=bytearray()
    last=monotonic()
    while monotonic()<deadline:
        remaining=min(deadline-monotonic(),args.lease_seconds-(monotonic()-last))
        if remaining<=0 or not select.select([sys.stdin.buffer],[],[],remaining)[0]:
            break
        import os
        block=os.read(sys.stdin.fileno(),MAX_LINE+1)
        if not block:
            break
        pending.extend(block)
        if len(pending)>MAX_LINE or pending.count(b'\n')>1:
            raise ValueError('Oversized or pipelined request.')
        if not pending.endswith(b'\n'):
            continue
        request=strict_loads(bytes(pending));pending.clear()
        response=session.dispatch(request)
        write_response(response)
        last=monotonic()
        if request['op']=='exit':
            return 0 if response.get('cleanup',{}).get('status')=='confirmed' else 2
    write_response(dict(schema_version=1,run_id=args.run_id,seq=session.seq,op='lease-ended',ok=False,
                        cleanup=session.clean()))
    return 2


def _report_failure(args,session,error_type,*,cleanup=False,primary_error_type=None):
    """Best-effort bounded protocol failure; never echo exception text or a cleanup object."""
    try:
        nonce=args.run_id if re.fullmatch('[0-9a-f]{32}',args.run_id) else None
        frame=dict(schema_version=1,run_id=nonce,seq=session.seq if session else 0,
                   op='failed',ok=False,error_type=error_type)
        if cleanup:
            frame.update(phase='cleanup',cleanup={'status':'unconfirmed'})
        if primary_error_type is not None:
            frame['primary_error_type']=primary_error_type
        write_response(frame)
    except (Exception,KeyboardInterrupt,SystemExit):
        pass  # A broken/interrupted pipe cannot prevent the final owned cleanup attempt.


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--bundle-sha256',required=True)
    parser.add_argument('--lease-seconds',type=float,default=3)
    args=parser.parse_args(argv)
    session=None
    exit_code=2
    primary_error_type=None
    try:
        if (sys.platform!='linux' or not .5<=args.lease_seconds<=5
                or not re.fullmatch('[0-9a-f]{64}',args.bundle_sha256)
                or args.bundle_sha256!=bundle_digest()):
            raise ValueError('Unsupported or changed helper contract.')
        session=CpuSession(args.run_id)
        def cancel(_number,_frame):
            raise KeyboardInterrupt()
        signal.signal(signal.SIGTERM,cancel)
        signal.signal(signal.SIGINT,cancel)
        exit_code=_serve(session,args)
    except (Exception,KeyboardInterrupt,SystemExit) as error:
        exit_code=2
        primary_error_type=category(error)
        _report_failure(args,session,primary_error_type)
    finally:
        if session is not None:
            try:
                cleanup=session.clean()
                if not isinstance(cleanup,dict) or cleanup.get('status')!='confirmed':
                    exit_code=2
                    _report_failure(args,session,'CleanupUnconfirmed',cleanup=True,
                                    primary_error_type=primary_error_type)
            except (Exception,KeyboardInterrupt,SystemExit) as error:
                exit_code=2
                _report_failure(args,session,category(error),cleanup=True,
                                primary_error_type=primary_error_type)
    return exit_code


if __name__=='__main__':
    raise SystemExit(main())
