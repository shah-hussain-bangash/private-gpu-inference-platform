"""Explicit new-child containment primitive; no model runner, adoption or admission authority.

Requires a predelegated cgroup v2 parent; never enables controllers or edits its limits.
WSL callers must put the claim/journal/log on an existing Windows-backed directory.
"""

from hashlib import sha256
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import secrets
import select
import subprocess
import sys
import threading
from time import monotonic, sleep

from rehearsal.report_store import checked_output


SOURCE_ROOT = Path(__file__).resolve().parents[1]
CGROUP_ROOT = Path('/sys/fs/cgroup')
BOOTSTRAP = '''import os,sys
group,fd,token=sys.argv[1:4]
with open(group, 'w') as target: target.write(str(os.getpid()))
os.write(int(fd),token.encode('ascii'))
os.close(int(fd))
if sys.stdin.buffer.readline(128) != (token+'\\n').encode('ascii'): sys.exit(125)
os.execv(sys.argv[4],sys.argv[4:])
'''


def bounded_wait(value):
    if type(value) not in (int,float) or not math.isfinite(value) or not .1 <= value <= 30:
        raise ValueError('Cleanup/handshake wait must be finite and within 0.1–30 seconds.')
    return value


def windows_storage_required():
    return 'microsoft' in Path('/proc/sys/kernel/osrelease').read_text().lower()


class OwnedCgroupWorkload:
    """One attempt, explicit release, persisted uncertain ownership; trusted coordinator API.

    This does not provide host-budget admission, external observer liveness or a lease
    against hostile file edits. The coordinator must supply those before release.
    """

    def __init__(self, delegated_parent, claim_path, journal_path):
        self.parent = Path(delegated_parent).resolve(strict=True)
        if self.parent == CGROUP_ROOT or not self.parent.is_relative_to(CGROUP_ROOT):
            raise ValueError('Requires an existing non-root delegated cgroup parent.')
        self.claim_path = checked_output(claim_path,SOURCE_ROOT)
        self.journal_path = checked_output(journal_path,SOURCE_ROOT)
        self.log_path = checked_output(str(self.journal_path)+'.worker.log',SOURCE_ROOT)
        if len({self.claim_path,self.journal_path,self.log_path}) != 3:
            raise ValueError('Claim, journal and worker log must be distinct.')
        if sys.platform != 'linux':
            raise OSError('Cgroup workload ownership requires Linux.')
        if windows_storage_required():
            if any(len(p.parent.resolve().parts)<4 or p.parent.resolve().parts[1]!='mnt'
                   or len(p.parent.resolve().parts[2])!=1 or not p.parent.resolve().parts[2].isalpha()
                   for p in (self.claim_path,self.journal_path,self.log_path)):
                raise ValueError('WSL ownership evidence requires Windows-backed storage.')
        self.run_id = secrets.token_hex(16)
        self.group = self.parent/('private-inference-'+self.run_id)
        self.process = self.claim = self.journal = self.log = None
        self.spawn_uncertain = False
        self.group_owned = False
        self.group_creation_uncertain = False
        self.pipe_close_errors = {}
        self.state = 'new'
        self._lock = threading.Lock()

    def _emit(self,event,**fields):
        row = dict(schema_version=1,run_id=self.run_id,event=event,
                   at_utc=datetime.now(timezone.utc).isoformat(),**fields)
        self.journal.write((json.dumps(row,allow_nan=False,sort_keys=True)+'\n').encode())
        self.journal.flush()
        os.fsync(self.journal.fileno())

    def _delegation(self):
        enabled = (self.parent/'cgroup.subtree_control').read_text().split()
        if not {'memory','pids'}.issubset(enabled) or not os.access(self.parent,os.W_OK):
            raise ValueError('Writable delegated memory/pids controllers are required; no parent settings changed.')

    def _make_group(self,memory_bytes,pids):
        self.group_creation_uncertain = True
        try:
            self.group.mkdir()  # Exclusive: never adopt or clean a pre-existing cgroup.
        except FileExistsError:
            self.group_creation_uncertain = False  # Exclusive creation was refused; not ours.
            raise
        self.group_owned = True
        self.group_creation_uncertain = False
        for name,value in [('memory.max',memory_bytes),('memory.swap.max',0),('pids.max',pids)]:
            (self.group/name).write_text(str(value))
            if (self.group/name).read_text().strip() != str(value):
                raise ValueError('Cgroup limit did not match the requested bound.')
        if not (self.group/'cgroup.kill').exists():
            raise ValueError('Owned scope must support cgroup.kill.')

    def _close_pipe_fd(self,fd,role):
        self.pipe_close_errors[role] = 'UnconfirmedClose'
        try:
            os.close(fd)
        except (Exception,KeyboardInterrupt,SystemExit) as error:
            self.pipe_close_errors[role] = type(error).__name__
            raise
        else:
            self.pipe_close_errors.pop(role,None)

    def _spawn_paused(self,argv,timeout):
        read_fd,write_fd = os.pipe()
        primary_error = None
        try:
            self.spawn_uncertain = True
            self.process = subprocess.Popen(
                [sys.executable,'-I','-S','-c',BOOTSTRAP,str(self.group/'cgroup.procs'),
                 str(write_fd),self.run_id,*argv],stdin=subprocess.PIPE,stdout=self.log,
                stderr=self.log,pass_fds=(write_fd,),start_new_session=True)
            self.spawn_uncertain = False
            closing_write_fd = write_fd
            self.pipe_close_errors['write'] = 'UnconfirmedClose'
            write_fd = None  # Never automatically retry an uncertain close by descriptor number.
            self._close_pipe_fd(closing_write_fd,'write')
            deadline = monotonic()+timeout
            receipt = b''
            while len(receipt)<32:
                remaining = deadline-monotonic()
                if remaining<=0 or not select.select([read_fd],[],[],remaining)[0]:
                    raise TimeoutError('Containment receipt deadline expired.')
                part = os.read(read_fd,32-len(receipt))
                if not part:
                    raise ValueError('Containment receipt ended before confirmation.')
                receipt += part
            if receipt != self.run_id.encode('ascii'):
                raise ValueError('Containment receipt identity mismatch.')
            members = (self.group/'cgroup.procs').read_text().split()
            if members != [str(self.process.pid)]:
                raise ValueError('Paused new child is not the sole owned scope member.')
        except BaseException as error:
            primary_error = error
            raise
        finally:
            close_errors = []
            for role,fd in [('read',read_fd),('write',write_fd)]:
                if fd is None:
                    continue
                try:
                    self._close_pipe_fd(fd,role)
                except (Exception,KeyboardInterrupt,SystemExit) as error:
                    close_errors.append(error)
            cancellation = next((error for error in [primary_error,*close_errors]
                                 if isinstance(error,(KeyboardInterrupt,SystemExit))),None)
            if cancellation is not None and cancellation is not primary_error:
                raise cancellation
            if primary_error is None and close_errors:
                raise close_errors[0]

    def prepare(self,argv,*,memory_bytes,pids,handshake_seconds=5):
        bounded_wait(handshake_seconds)
        if (not isinstance(argv,(tuple,list)) or not 1<=len(argv)<=64
                or any(not isinstance(a,str) or not a or '\x00' in a or len(a)>4096 for a in argv)
                or not Path(argv[0]).is_absolute() or type(memory_bytes) is not int
                or not 64*1024**2<=memory_bytes<=128*1024**3 or type(pids) is not int or not 2<=pids<=512):
            raise ValueError('An explicit bounded command and resource contract are required.')
        if not self._lock.acquire(blocking=False):
            raise RuntimeError('Workload lifecycle operation already in progress.')
        try:
            if self.state != 'new':
                raise RuntimeError('This owner retains an attempt; no automatic reuse.')
            self._delegation()  # Fail before claim/spawn when delegation is unavailable.
            self.claim = self.claim_path.open('xb')
            self.state = 'claimed'
            self.claim.write(self.run_id.encode('ascii'))
            self.claim.flush()
            os.fsync(self.claim.fileno())
            self.journal = self.journal_path.open('xb')
            self._emit('claim-retained',memory_bytes=memory_bytes,pids=pids,
                       bootstrap_sha256=sha256(BOOTSTRAP.encode()).hexdigest(),
                       authority='containment only; host admission not evaluated')
            self._make_group(memory_bytes,pids)
            self.log = self.log_path.open('xb')
            self._spawn_paused(list(argv),handshake_seconds)
            self.state = 'paused'
            self._emit('containment-confirmed',workload_executed=False)
        finally:
            self._lock.release()

    def release(self):
        """Trusted coordinator must first durably approve a fresh external host check."""
        if not self._lock.acquire(blocking=False):
            raise RuntimeError('Workload lifecycle operation already in progress.')
        try:
            if self.state != 'paused' or self.process.poll() is not None:
                raise RuntimeError('Only the confirmed paused child can be released.')
            self._emit('workload-release-requested',admission_authority='external coordinator required')
            self.state = 'release-uncertain'  # A pipe error cannot prove the exec token was not received.
            self.process.stdin.write((self.run_id+'\n').encode('ascii'))
            self.process.stdin.flush()
            self.process.stdin.close()
            self.state = 'released'
        finally:
            self._lock.release()

    def populated(self):
        """Observe only this attempt's owned scope; parent exit is not scope exit."""
        if not self.group_owned or self.state not in ('paused','release-uncertain','released'):
            raise RuntimeError('No active owned scope to observe.')
        with (self.group/'cgroup.events').open('rb') as events_file:
            raw = events_file.read(4097)
        if len(raw)>4096:
            raise ValueError('Oversized cgroup events.')
        rows = [line.split() for line in raw.decode('ascii').splitlines()]
        events = dict(rows)
        if len(events)!=len(rows) or events.get('populated') not in ('0','1'):
            raise ValueError('Invalid cgroup population observation.')
        return events['populated']=='1'

    def abort(self,wait_seconds=5):
        """Signal only new owned handle/scope; retain claim after any uncertain receipt."""
        bounded_wait(wait_seconds)
        if not self._lock.acquire(blocking=False):
            raise RuntimeError('Workload lifecycle operation already in progress.')
        result = dict(status='unconfirmed',child_wait=False,scope_empty=False,failures={})
        original_cancel = None
        try:
            if self.state in ('new','confirmed'):
                raise RuntimeError('No retained attempt to clean.')
            child = self.process
            if child is not None:
                try:
                    if child.poll() is None:
                        try:
                            child.terminate()
                        except ProcessLookupError:
                            pass  # Still require a wait receipt.
                    try:
                        child.wait(timeout=wait_seconds)
                    except subprocess.TimeoutExpired:
                        try:
                            child.kill()
                        except ProcessLookupError:
                            pass
                        child.wait(timeout=wait_seconds)
                    result['child_wait'] = True
                    if child.stdin is not None and not child.stdin.closed:
                        child.stdin.close()
                except (Exception,KeyboardInterrupt,SystemExit) as error:
                    result['failures']['child'] = type(error).__name__
                    if isinstance(error,(KeyboardInterrupt,SystemExit)):
                        original_cancel = error
            elif not self.spawn_uncertain:
                result['child_wait'] = True  # No factory invocation / child existed.
            if self.group_owned:
                try:
                    (self.group/'cgroup.kill').write_text('1')
                    deadline = monotonic()+wait_seconds
                    while True:
                        rows = [line.split() for line in (self.group/'cgroup.events').read_text().splitlines()]
                        events = dict(rows)
                        if len(events)!=len(rows):
                            raise ValueError('Duplicate cgroup event keys.')
                        if events.get('populated')=='0':
                            result['scope_empty'] = True
                            break
                        if events.get('populated')!='1':
                            raise ValueError('Invalid cgroup population observation.')
                        if monotonic()>=deadline:
                            raise TimeoutError('Owned cgroup remains populated.')
                        sleep(.02)
                except (Exception,KeyboardInterrupt,SystemExit) as error:
                    result['failures']['scope'] = type(error).__name__
                    if isinstance(error,(KeyboardInterrupt,SystemExit)):
                        original_cancel = original_cancel or error
            else:
                result['scope_empty'] = not self.group_creation_uncertain
            if self.group_creation_uncertain:
                result['failures']['scope_creation'] = 'UnconfirmedCreation'
            if self.spawn_uncertain:
                result['failures']['spawn'] = 'UnconfirmedCreation'
            if self.pipe_close_errors:
                result['failures']['pipes'] = 'UnconfirmedClosure'
                result['pipe_close_errors'] = dict(self.pipe_close_errors)
            if result['failures'] or not result['child_wait'] or not result['scope_empty']:
                if self.journal:
                    self._emit('cleanup-unconfirmed',**result)
                return result
            if self.log:
                self.log.close()
            if self.group_owned:
                self.group.rmdir()  # No recursive cleanup or adoption of child directories.
                self.group_owned = False
            self._emit('cleanup-confirmed',child_wait=True,scope_empty=True)
            self.journal.close()
            self.claim.close()
            if self.claim_path.read_text() != self.run_id:
                raise ValueError('Persistent claim identity changed; retained for review.')
            self.claim_path.unlink()
            self.state = 'confirmed'
            self.process = None
            result['status'] = 'confirmed'
            return result
        except (Exception,KeyboardInterrupt,SystemExit) as error:
            result['failures']['finalization'] = type(error).__name__
            if isinstance(error,(KeyboardInterrupt,SystemExit)):
                original_cancel = original_cancel or error
            return result
        finally:
            self._lock.release()
            if original_cancel is not None:
                raise original_cancel
