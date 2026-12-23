"""Owned Windows observer/CPU-timer fixtures only; no model, GPU or existing service control."""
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
from rehearsal.host_monitor_guard import assess
from rehearsal.windows_host_monitor import read_journal,inspect_journal

assert sys.platform == 'win32'
git = ['C:/Program Files/Git/cmd/git.exe','-c','safe.directory='+root.as_posix(),'-c','core.safecrlf=false']
revision = subprocess.check_output(git+['rev-parse','HEAD'],cwd=root,text=True).strip()
assert subprocess.check_output(git+['show','--format=%s','-s'],cwd=root,text=True).strip() == 'Add fail-closed host-monitor freshness signal'
assert not subprocess.check_output(git+['status','--porcelain'],cwd=root,text=True).strip()
sources = {name:sha256((root/name).read_bytes()).hexdigest() for name in (
    'rehearsal/windows_host_monitor.py','rehearsal/host_monitor_guard.py','tests/test_host_monitor_guard.py')}
output = chat/'outputs/host-guard-trial-2026-12-12.json'
assert not output.exists()
record = {'schema_version':1,'scope':'Windows host observation and disposable CPU-control fixtures; no inference',
    'started_at':datetime.now(timezone.utc).isoformat(),'measurement_source_revision':revision,
    'source_sha256':sources,'harness_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
    'python_version':sys.version.split()[0],'trials':[],
    'new_gpu_startups':0,'new_inference_requests':0,'existing_service_signals':0,
    'heldout':'not queried; review remains pending','release_decision':'not evaluated'}

for name in ('owned-observer-loss','alive-but-stale'):
    journal = chat/'outputs'/('host-guard-'+name+'-2026-12-12.jsonl')
    assert not journal.exists()
    observer,fixture = None,None
    row = {'name':name,'journal_name':journal.name,'observation_floor_mib':1024,
        'floor_scope':'demonstration observation bound; no validated model host-memory budget',
        'execution_status':'starting','cleanup':{}}
    started = monotonic()
    try:
        interval = 1 if name=='owned-observer-loss' else 2
        observer = subprocess.Popen([sys.executable,'-m','rehearsal.windows_host_monitor',
            '--output',str(journal),'--samples','60','--interval',str(interval),'--minimum-headroom-mib','1024'],
            cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = monotonic()+15
        while monotonic() < deadline:
            if observer.poll() is not None:
                raise RuntimeError('Observer ended before fixture readiness.')
            if journal.exists():
                try:
                    raw,rows,header,samples,terminal,partial = read_journal(journal)
                    if samples and not partial and terminal is None:
                        break
                except (ValueError,KeyError,OSError):
                    pass
            sleep(.02)
        else:
            raise TimeoutError('Observer fixture readiness deadline exceeded.')
        contract = {'expected_run_id':header['run_id'],
            'expected_implementation_sha256':sources['rehearsal/windows_host_monitor.py'],
            'expected_floor_mib':1024,'max_age_seconds':5}
        row['bound_run_id'] = header['run_id']
        row['initial_guard'] = assess(journal,observer_alive=observer.poll() is None,**contract)
        if row['initial_guard']['status'] != 'current-within-observation-bound':
            raise RuntimeError('Fixture initial observation not current.')
        if name=='owned-observer-loss':
            # A fixed timer is the only workload accepted by this disposable harness.
            fixture = subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'],
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
            observer.terminate()
            observer.wait(timeout=5)
            event = monotonic()
            row['after_observer_exit_guard'] = assess(journal,observer_alive=observer.poll() is None,**contract)
            if row['after_observer_exit_guard']['status'] != 'hold':
                raise RuntimeError('Lost observer did not hold fixture.')
            if fixture.poll() is not None:
                raise RuntimeError('CPU fixture exited before the owned abort check.')
            row['fixed_cpu_fixture_termination_requested'] = True
            fixture.terminate()
            fixture.wait(timeout=5)
            row['guard_and_fixture_exit_seconds'] = monotonic()-event
            row['fixed_cpu_fixture_exit_confirmed'] = True
            row['fixed_cpu_fixture_returncode'] = fixture.returncode
        else:
            # Intentionally shorter than the configured 2 s sampling interval.
            # This is a synthetic freshness policy input, not a production contract.
            sleep(.4)
            contract['max_age_seconds'] = .2
            row['synthetic_max_age_seconds'] = .2
            row['observer_interval_seconds'] = interval
            row['stale_guard'] = assess(journal,observer_alive=observer.poll() is None,**contract)
            if 'stale-observation' not in row['stale_guard']['reasons']:
                raise RuntimeError('Synthetic stale observation not held.')
            row['observer_alive_at_stale_check'] = observer.poll() is None
            observer.terminate()
            observer.wait(timeout=5)
        row['execution_status'] = 'completed'
    except Exception as error:
        row['execution_status'] = 'failed'
        row['failure_type'] = type(error).__name__
    finally:
        for label,child in (('observer',observer),('cpu_fixture',fixture)):
            if child is None:
                continue
            try:
                if child.poll() is None:
                    child.terminate()
                stdout,stderr = child.communicate(timeout=5)
                row['cleanup'][label] = {'direct_child_exit_confirmed':True,'returncode':child.returncode,
                    'stdout_bytes':len(stdout),'stderr_bytes':len(stderr),'stderr_sha256':sha256(stderr).hexdigest()}
            except Exception as error:
                row['cleanup'][label] = {'direct_child_exit_confirmed':False,'failure_type':type(error).__name__}
        if journal.exists():
            try:
                row['journal_summary'] = inspect_journal(journal)
            except Exception as error:
                row['execution_status'] = 'failed'
                row['journal_failure_type'] = type(error).__name__
        row['elapsed_seconds'] = monotonic()-started
        record['trials'].append(row)
        output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n',encoding='utf-8')
        print(json.dumps(row),flush=True)

record['finished_at'] = datetime.now(timezone.utc).isoformat()
record['sources_unchanged'] = all(sha256((root/name).read_bytes()).hexdigest() == digest for name,digest in sources.items())
record['source_clean_after'] = not bool(subprocess.check_output(git+['status','--porcelain'],cwd=root,text=True).strip())
record['limits'] = ['Liveness came from newly owned process handles; no existing process was searched for or signalled.',
    'The CPU fixture is a fixed Python sleep, not a model, service or inference request.',
    'Floors/max-age values are demonstration/synthetic contracts, not validated model admission/abort criteria.',
    'No WSL restart, host failure, power loss, remote attestation or model-supervisor acceptance was exercised.',
    'Timing is fixture control/cleanup only, not an inference latency, service RTO or production SLO.',
    'The guard emits a signal only; termination is performed separately by this disposable owned-child harness.']
output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'source_revision':revision,'trials':len(record['trials']),'report':output.name}),flush=True)
