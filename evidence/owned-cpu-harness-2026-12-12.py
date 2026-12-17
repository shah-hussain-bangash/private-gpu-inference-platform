"""Native Windows fixed-timer ownership checks; no model or existing-service control."""
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic,sleep

chat = Path(__file__).resolve().parents[1]
root = chat/'work/quality-portfolio'
sys.path.insert(0,str(root))
from rehearsal.owned_cpu_fixture import OwnedCpuTimer,final_status
from rehearsal.host_monitor_guard import assess
from rehearsal.windows_host_monitor import read_journal,inspect_journal

assert sys.platform == 'win32'
git = ['C:/Program Files/Git/cmd/git.exe','-c','safe.directory='+root.as_posix(),'-c','core.safecrlf=false']
revision = subprocess.check_output(git+['rev-parse','HEAD'],cwd=root,text=True).strip()
assert subprocess.check_output(git+['show','--format=%s','-s'],cwd=root,text=True).strip() == 'Add owned CPU fixture cleanup controls'
assert not subprocess.check_output(git+['status','--porcelain'],cwd=root,text=True).strip()
sources = {name:sha256((root/name).read_bytes()).hexdigest() for name in (
    'rehearsal/owned_cpu_fixture.py','tests/test_owned_cpu_fixture.py',
    'rehearsal/host_monitor_guard.py','rehearsal/windows_host_monitor.py')}
output = chat/'outputs/owned-cpu-trial-2026-12-12.json'
assert not output.exists()
record = {'schema_version':1,'scope':'native Windows fixed CPU timers; no inference or existing-service recovery',
    'started_at':datetime.now(timezone.utc).isoformat(),'measurement_source_revision':revision,
    'source_sha256':sources,'harness_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
    'python_version':sys.version.split()[0],'trials':[],
    'new_gpu_startups':0,'new_inference_requests':0,'existing_service_signals':0,
    'heldout':'not queried; review remains pending','release_decision':'not evaluated'}

for name in ('guard-held-owned-timer','already-exited-timer'):
    log = chat/'outputs'/('owned-cpu-'+name+'-2026-12-12.private.log')
    journal = chat/'outputs'/('owned-cpu-'+name+'-2026-12-12.jsonl')
    assert not log.exists() and not journal.exists()
    timer = OwnedCpuTimer(log)
    observer = None
    row = {'name':name,'execution_status':'starting','cleanup':{}}
    started = monotonic()
    try:
        if name=='guard-held-owned-timer':
            observer = subprocess.Popen([sys.executable,'-m','rehearsal.windows_host_monitor',
                '--output',str(journal),'--samples','60','--interval','1','--minimum-headroom-mib','1024'],
                cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
            deadline = monotonic()+15
            while monotonic() < deadline:
                if observer.poll() is not None:
                    raise RuntimeError('Owned observer ended before the fixture.')
                if journal.exists():
                    try:
                        _,_,header,samples,terminal,partial = read_journal(journal)
                        if samples and not terminal and not partial:
                            break
                    except (OSError,ValueError,KeyError):
                        pass
                sleep(.02)
            else:
                raise TimeoutError('Observer readiness deadline exceeded.')
            contract = {'expected_run_id':header['run_id'],
                'expected_implementation_sha256':sources['rehearsal/windows_host_monitor.py'],
                'expected_floor_mib':1024,'max_age_seconds':5}
            row['bound_run_id'] = header['run_id']
            row['initial_guard'] = assess(journal,observer_alive=observer.poll() is None,**contract)
            if row['initial_guard']['status'] != 'current-within-observation-bound':
                raise RuntimeError('Initial fixture observation not current.')
            timer.start(30)
            observer.terminate()
            observer.wait(timeout=5)
            event = monotonic()
            row['hold_guard'] = assess(journal,observer_alive=observer.poll() is None,**contract)
            if row['hold_guard']['status'] != 'hold':
                raise RuntimeError('Owned observer loss did not hold.')
            row['cleanup']['timer'] = timer.stop()
            row['guard_and_timer_cleanup_seconds'] = monotonic()-event
            if not row['cleanup']['timer']['terminate_requested']:
                raise RuntimeError('Active-timer termination was not observed.')
        else:
            timer.start(1)
            sleep(1.5)
            row['cleanup']['timer'] = timer.stop()
            if row['cleanup']['timer'].get('terminate_requested') or row['cleanup']['timer'].get('returncode') != 0:
                raise RuntimeError('Expected naturally completed timer was not observed.')
        row['execution_status'] = 'completed'
    except (Exception,KeyboardInterrupt) as error:
        row['execution_status'] = 'cancelled' if isinstance(error,KeyboardInterrupt) else 'failed'
        row['failure_type'] = type(error).__name__
    finally:
        if 'timer' not in row['cleanup']:
            try:
                row['cleanup']['timer'] = timer.stop()
            except BaseException as error:
                row['cleanup']['timer'] = {'status':'unconfirmed','failure_type':type(error).__name__}
        if observer is not None:
            try:
                if observer.poll() is None:
                    observer.terminate()
                stdout,stderr = observer.communicate(timeout=5)
                row['cleanup']['observer'] = {'status':'confirmed','wait_receipt':True,
                    'returncode':observer.returncode,'stdout_bytes':len(stdout),'stderr_bytes':len(stderr),
                    'stderr_sha256':sha256(stderr).hexdigest()}
            except BaseException as error:
                row['cleanup']['observer'] = {'status':'unconfirmed','failure_type':type(error).__name__}
        row['final_status'] = final_status(row['execution_status'],row['cleanup'])
        row['timer_ownership_clear'] = timer.ownership_clear
        if log.exists():
            row['private_timer_log'] = {'bytes':log.stat().st_size,'sha256':sha256(log.read_bytes()).hexdigest()}
        if journal.exists():
            row['journal_name'] = journal.name
            try:
                row['journal_summary'] = inspect_journal(journal)
            except Exception as error:
                row['journal_failure_type'] = type(error).__name__
                row['final_status'] = 'failed'
        row['elapsed_seconds'] = monotonic()-started
        record['trials'].append(row)
        output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        print(json.dumps(row),flush=True)

record['finished_at'] = datetime.now(timezone.utc).isoformat()
record['sources_unchanged'] = all(sha256((root/name).read_bytes()).hexdigest() == digest for name,digest in sources.items())
record['source_clean_after'] = not bool(subprocess.check_output(git+['status','--porcelain'],cwd=root,text=True).strip())
record['limits'] = ['The owner creates only its fixed isolated Python timer; it accepts no PID or arbitrary command.',
    'Native cases demonstrate successful cleanup; signal/wait/creation/log failures are separately simulated in unit controls.',
    'Wait receipts confirm the owned Python handle, not exhaustive descendant/device resource cleanup.',
    'A factory error without a returned handle remains uncertain and is not automatically retried.',
    'Timing is CPU-fixture lifecycle/control only, not inference latency, service RTO or production SLO.',
    'No GPU, WSL restart, host loss, model admission/abort or existing service was exercised.']
output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'source_revision':revision,'trials':len(record['trials']),'report':output.name}),flush=True)
