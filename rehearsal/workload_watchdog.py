"""External Windows watchdog for an explicitly CPU-only owned WSL helper.

No model startup command or admission path is implemented by this module.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import secrets
import subprocess
import sys
from time import monotonic, sleep
import os

from rehearsal.host_monitor_guard import assess
from rehearsal.report_store import checked_output
from rehearsal.workload_bridge import OwnedCpuBridge
from rehearsal.workload_helper import bundle_digest


ROOT=Path(__file__).resolve().parents[1]
MONITOR=ROOT/'rehearsal/windows_host_monitor.py'
WSL_EXECUTABLE=str(Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/wsl.exe')


def wsl_path(path):
    path=Path(path).resolve()
    if not re.fullmatch('[A-Za-z]:',path.drive):
        raise ValueError('An existing local Windows volume is required.')
    return '/mnt/'+path.drive[0].lower()+path.as_posix()[2:]


class HostHold(Exception):
    pass


class NativeHostObserver:
    def __init__(self,path,commit_floor_mib,physical_floor_mib,max_age):
        self.path=checked_output(path,ROOT)
        self.error_path=checked_output(str(self.path)+'.stderr.log',ROOT)
        self.commit_floor_mib,self.physical_floor_mib,self.max_age=commit_floor_mib,physical_floor_mib,max_age
        self.run_id=secrets.token_hex(16)
        self.source_sha256=sha256(MONITOR.read_bytes()).hexdigest()
        self.process=self.log=None
        self.spawn_uncertain=False

    def start(self):
        if sys.platform!='win32' or self.process is not None or self.spawn_uncertain:
            raise ValueError('Requires one new native Windows observer.')
        if self.path.exists():
            raise FileExistsError('Observer journal already exists.')
        self.log=self.error_path.open('xb')
        self.spawn_uncertain=True
        self.process=subprocess.Popen([sys.executable,'-E','-s','-m','rehearsal.windows_host_monitor',
            '--output',str(self.path),'--samples','400','--interval','0.25',
            '--minimum-headroom-mib',str(self.commit_floor_mib),'--run-id',self.run_id],
            cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=self.log,
            creationflags=subprocess.CREATE_NO_WINDOW)
        self.spawn_uncertain=False

    def check(self):
        return assess(self.path,expected_run_id=self.run_id,expected_implementation_sha256=self.source_sha256,
                      expected_floor_mib=self.commit_floor_mib,minimum_physical_mib=self.physical_floor_mib,
                      observer_alive=self.process is not None and self.process.poll() is None,
                      max_age_seconds=self.max_age)

    def stop(self):
        result={'status':'unconfirmed','wait_receipt':False,'failures':{}}
        original_cancel=None
        def failure(role,error):
            nonlocal original_cancel
            result['failures'].setdefault('observer',type(error).__name__)
            result['failures'][role]=type(error).__name__
            if isinstance(error,(KeyboardInterrupt,SystemExit)) and original_cancel is None:
                original_cancel=error
        if self.process is not None:
            try:
                if self.process.poll() is None:
                    try:
                        self.process.terminate()
                    except ProcessLookupError:
                        pass
            except (Exception,KeyboardInterrupt,SystemExit) as error:
                failure('signal',error)
            try:
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    try:
                        self.process.kill()
                    except ProcessLookupError:
                        pass  # Disappearance still requires the subsequent wait receipt.
                    self.process.wait(timeout=3)
                result['wait_receipt']=True
            except (Exception,KeyboardInterrupt,SystemExit) as error:
                failure('wait',error)
        elif not self.spawn_uncertain:
            result['wait_receipt']=True
        else:
            result['failures']['spawn']='UnconfirmedCreation'
        # Closing our parent copy of stderr neither proves nor substitutes for child exit.
        try:
            if self.log is not None:
                self.log.close()
        except (Exception,KeyboardInterrupt,SystemExit) as error:
            failure('log_close',error)
        if result['wait_receipt'] and not result['failures']:
            result['status']='confirmed'
        if original_cancel is not None:
            raise original_cancel
        return result


@dataclass(frozen=True)
class CpuAttempt:
    distro:str
    linux_python:str
    delegated_parent:str
    claim:Path
    journal:Path
    observer_journal:Path
    duration_seconds:int
    memory_bytes:int
    pids:int
    commit_floor_mib:int
    physical_floor_mib:int
    max_age_seconds:float=2.5
    task:str='cpu-timer-v1'

    def validate(self):
        if (not isinstance(self.task,str) or self.task not in ('cpu-timer-v1','cpu-descendant-v1')
                or type(self.duration_seconds) is not int
                or (self.task=='cpu-descendant-v1' and self.duration_seconds<2)
                or not re.fullmatch('[A-Za-z0-9_.-]{1,64}',self.distro)
                or not self.linux_python.startswith('/') or '\x00' in self.linux_python
                or len(self.linux_python)>512 or not self.delegated_parent.startswith('/sys/fs/cgroup/')
                or type(self.duration_seconds) is not int or not 1<=self.duration_seconds<=30
                or type(self.memory_bytes) is not int or not 64*1024**2<=self.memory_bytes<=2*1024**3
                or type(self.pids) is not int or not 2<=self.pids<=32
                or any(type(x) is not int or not 1<=x<=1024**2 for x in (self.commit_floor_mib,self.physical_floor_mib))
                or type(self.max_age_seconds) not in (int,float) or not math.isfinite(self.max_age_seconds)
                or not .5<=self.max_age_seconds<=5):
            raise ValueError('Invalid explicit CPU fixture contract.')
        if any(not Path(p).is_absolute() for p in (self.claim,self.journal,self.observer_journal)):
            raise ValueError('Absolute ownership/evidence paths are required.')
        paths=[checked_output(p,ROOT) for p in (self.claim,self.journal,self.observer_journal)]
        paths += [checked_output(str(self.journal)+suffix,ROOT) for suffix in
                  ('.helper.stderr.log','.linux.claim','.linux.jsonl','.linux.jsonl.worker.log')]
        paths += [checked_output(str(self.observer_journal)+'.stderr.log',ROOT)]
        if len(set(p.resolve() for p in paths))!=len(paths):
            raise ValueError('Ownership/evidence paths must be distinct.')


class CpuWatchdog:
    def __init__(self,config):
        config.validate()
        self.config=config
        self.run_id=secrets.token_hex(16)
        self.claim=self.journal=self.error_log=None
        self.observer=self.bridge=None
        self.state='new'
        self.last_host_signal=None
        self.helper_python_version=None

    def _emit(self,event,**fields):
        row=dict(schema_version=1,run_id=self.run_id,at_utc=datetime.now(timezone.utc).isoformat(),event=event,**fields)
        self.journal.write((json.dumps(row,allow_nan=False,sort_keys=True)+'\n').encode())
        self.journal.flush();os.fsync(self.journal.fileno())

    def _running_distro(self):
        raw=subprocess.check_output([WSL_EXECUTABLE,'--list','--running','--quiet'],timeout=5,stderr=subprocess.DEVNULL,
                                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0)
        text=raw.decode('utf-16-le') if b'\x00' in raw else raw.decode('utf-8')
        names=text.lstrip('\ufeff').split()
        if self.config.distro not in names:
            raise ValueError('The approved distro must already be running; it will not be started here.')

    def _host(self):
        value=self.observer.check()
        self.last_host_signal=value
        if value.get('status')!='current-within-observation-bound':
            self._emit('host-hold',reasons=value.get('reasons',[]))
            raise HostHold('External host observation held the CPU fixture.')
        return value

    def _start_bridge(self):
        c=self.config
        digest=bundle_digest()
        self.error_log=checked_output(str(c.journal)+'.helper.stderr.log',ROOT).open('xb')
        self.bridge=OwnedCpuBridge(self.run_id,digest)
        command=[WSL_EXECUTABLE,'--distribution',c.distro,'--cd',wsl_path(ROOT),'--exec',
                 c.linux_python,'-E','-s','-m','rehearsal.workload_helper','--run-id',self.run_id,
                 '--bundle-sha256',digest,'--lease-seconds','3']
        self.bridge.start(command,self.error_log)
        hello=self.bridge.hello(timeout=5,tick=self._host)
        self.helper_python_version=hello['python_version']
        self._emit('helper-connected',bundle_sha256=digest,python_version=self.helper_python_version,cpu_only=True)

    def run(self):
        c=self.config
        if sys.platform!='win32' or self.state!='new':
            raise ValueError('One explicit Windows CPU fixture attempt per coordinator.')
        self._running_distro()  # Read-only check, before persistent claim/child creation.
        self.claim=checked_output(c.claim,ROOT).open('xb')
        self.state='claimed'
        report=dict(schema_version=1,scope='CPU-only external watchdog/owned WSL helper; no model admission',
                    run_id=self.run_id,execution_status='failed',cleanup_status='unconfirmed',
                    workload_release_state='not-requested',model_requests=0,task=c.task,
                    fixture_validation_status='failed',descendant_observed=False)
        original_cancel=None
        phase='claim'
        started=monotonic()
        try:
            self.claim.write(self.run_id.encode());self.claim.flush();os.fsync(self.claim.fileno())
            self.journal=checked_output(c.journal,ROOT).open('xb')
            self._emit('claim-retained',cpu_only=True,task=c.task,commit_floor_mib=c.commit_floor_mib,
                       physical_floor_mib=c.physical_floor_mib,max_age_seconds=c.max_age_seconds,
                       duration_seconds=c.duration_seconds,memory_bytes=c.memory_bytes,pids=c.pids,
                       helper_bundle_sha256=bundle_digest(),
                       python_version=list(sys.version_info[:3]),
                       coordinator_source_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
            phase='observer-start'
            self.observer=NativeHostObserver(c.observer_journal,c.commit_floor_mib,c.physical_floor_mib,c.max_age_seconds)
            self.observer.start()
            phase='observer-admission'
            until=monotonic()+5
            while True:
                signal=self.observer.check();self.last_host_signal=signal
                if signal.get('status')=='current-within-observation-bound':
                    break
                reasons=set(signal.get('reasons',[]))
                # Wait only for the first exclusive observer file/sample, never for a breach/source mismatch.
                if not reasons.issubset({'journal-missing-or-invalid','no-complete-sample'}) or monotonic()>=until:
                    raise HostHold('Initial observation unavailable or held.')
                sleep(.05)
            self._emit('observer-current',journal_sha256=signal['journal_sha256'],
                       observer_run_id=self.observer.run_id,observer_source_sha256=self.observer.source_sha256)
            phase='helper-start'
            self._start_bridge()
            phase='prepare'
            prepared=self.bridge.request('prepare',tick=self._host,task=c.task,
                duration_seconds=c.duration_seconds,memory_bytes=c.memory_bytes,pids=c.pids,
                parent=c.delegated_parent,claim=wsl_path(Path(str(c.journal)+'.linux.claim')),
                journal=wsl_path(Path(str(c.journal)+'.linux.jsonl')))
            if prepared.get('ok') is not True or prepared.get('state')!='paused':
                report['helper_error_type']=prepared.get('error_type','UnexpectedError')
                raise HostHold('CPU containment preparation refused.')
            scope_id=prepared.get('scope_run_id')
            if not isinstance(scope_id,str) or not re.fullmatch('[0-9a-f]{32}',scope_id):
                raise HostHold('CPU scope identity was not confirmed.')
            report['scope_run_id']=scope_id
            self._emit('helper-prepared',helper_run_id=self.run_id,scope_run_id=scope_id)
            signal=self._host()
            self._emit('cpu-release-authorized',journal_sha256=signal['journal_sha256'],
                       authority='explicit CPU fixture only; no model permission')
            phase='release'
            report['workload_release_state']='requested-unconfirmed'
            released=self.bridge.request('release',tick=self._host)
            if released.get('ok') is not True or released.get('state')!='released':
                raise HostHold('CPU release unconfirmed.')
            report['workload_release_state']='confirmed'
            deadline=monotonic()+c.duration_seconds+2
            phase='running'
            while True:
                status=self.bridge.request('status',tick=self._host)
                if status.get('ok') is not True:
                    raise HostHold('CPU helper status failed.')
                if type(status.get('scope_populated')) is not bool:
                    raise HostHold('CPU scope population unconfirmed.')
                if status.get('child_exited') is True:
                    if type(status.get('child_returncode')) is not int or status['child_returncode']!=0:
                        raise HostHold('CPU workload did not exit successfully.')
                    if c.task=='cpu-descendant-v1':
                        if status.get('descendant_session_confirmed') is not True or not status['scope_populated']:
                            raise HostHold('Parent exit did not prove a live session-changing descendant.')
                        self._emit('descendant-observed',parent_exited=True,session_changed=True,scope_populated=True)
                        report['descendant_observed']=True
                        report['execution_status']='aborted-by-design'
                        break  # Always use scoped cleanup; parent wait alone is insufficient.
                    if not status['scope_populated']:
                        report['execution_status']='completed'
                        break
                if monotonic()>=deadline:
                    raise TimeoutError('CPU fixture execution budget exhausted.')
                sleep(.1)
        except BaseException as error:
            report['execution_status']='cancelled' if isinstance(error,(KeyboardInterrupt,SystemExit)) else 'failed'
            report['error_type']=type(error).__name__
            report['failed_phase']=phase
            original_cancel=error if isinstance(error,(KeyboardInterrupt,SystemExit)) else None
        finally:
            cleanups={}
            for name,resource,method in [('helper',self.bridge,'cleanup'),('observer',self.observer,'stop')]:
                try:
                    cleanups[name]=getattr(resource,method)() if resource is not None else {'status':'confirmed','not_created':True}
                except BaseException as error:
                    cleanups[name]={'status':'unconfirmed','error_type':type(error).__name__}
                    if isinstance(error,(KeyboardInterrupt,SystemExit)):
                        original_cancel=original_cancel or error
                        report['execution_status']='cancelled'
            report['cleanups']=cleanups
            confirmed=all(x.get('status')=='confirmed' for x in cleanups.values())
            finalization_ok=True
            try:
                self._emit('cleanup-observed',execution_status=report['execution_status'],cleanups=cleanups,
                           authority='not final acceptance; fixed claim receipt required')
            except BaseException as error:
                finalization_ok=False
                report['finalization_error_type']=type(error).__name__
                if isinstance(error,(KeyboardInterrupt,SystemExit)):
                    original_cancel=original_cancel or error
                    report['execution_status']='cancelled'
            # Retaining the claim is independent of closing every owned handle.
            # A failed write/close must neither leak the remaining files nor permit overlap.
            for name,stream in [('helper_stderr',self.error_log),('journal',self.journal),('claim',self.claim)]:
                if stream is None:
                    continue
                try:
                    stream.close()
                except BaseException as error:
                    finalization_ok=False
                    report.setdefault('file_close_errors',{})[name]=type(error).__name__
                    report.setdefault('finalization_error_type',type(error).__name__)
                    if isinstance(error,(KeyboardInterrupt,SystemExit)):
                        original_cancel=original_cancel or error
                        report['execution_status']='cancelled'
            if confirmed and finalization_ok:
                try:
                    if Path(c.claim).read_text()!=self.run_id:
                        raise ValueError('Fixed claim changed identity.')
                    Path(c.claim).unlink()
                    report['cleanup_status']='confirmed'
                    self.state='confirmed'
                except BaseException as error:
                    report['finalization_error_type']=type(error).__name__
                    if isinstance(error,(KeyboardInterrupt,SystemExit)):
                        original_cancel=original_cancel or error
                        report['execution_status']='cancelled'
            if report['execution_status'] in ('completed','aborted-by-design') and report['cleanup_status']!='confirmed':
                report['execution_status']='failed'
            if report['execution_status'] in ('completed','aborted-by-design') and report['cleanup_status']=='confirmed':
                report['fixture_validation_status']='passed'
            report['claim_retained']=Path(c.claim).exists()
            report['release_decision']='not evaluated'
            report['last_host_signal']=self.last_host_signal
            report['helper_python_version']=self.helper_python_version
            report['elapsed_seconds']=round(monotonic()-started,6)
            self.last_report=report
        if original_cancel is not None:
            raise original_cancel
        return report
