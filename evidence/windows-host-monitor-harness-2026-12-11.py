"""Three bounded read-only Windows observations; only the new observer child is terminated."""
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
from rehearsal.windows_host_monitor import inspect_journal,sample_windows

assert sys.platform == 'win32'
revision = subprocess.check_output(['C:/Program Files/Git/cmd/git.exe','-c','safe.directory='+root.as_posix(),'rev-parse','HEAD'],cwd=root,text=True).strip()
assert not subprocess.check_output(['C:/Program Files/Git/cmd/git.exe','-c','safe.directory='+root.as_posix(),'-c','core.safecrlf=false','status','--porcelain'],cwd=root,text=True).strip()
assert subprocess.check_output(['C:/Program Files/Git/cmd/git.exe','-c','safe.directory='+root.as_posix(),'show','--format=%s','-s'],cwd=root,text=True).strip() == 'Add observation-only Windows host-memory journal'
source = root/'rehearsal/windows_host_monitor.py'
source_hash = sha256(source.read_bytes()).hexdigest()
test_hash = sha256((root/'tests/test_windows_host_monitor.py').read_bytes()).hexdigest()
output = chat/'outputs/windows-host-monitor-trial-2026-12-11.json'
assert not output.exists()
before = sample_windows()
assert before['commit_limit_bytes'] < 1024**4,'Synthetic floor no longer guaranteed above current limit.'
record = {'schema_version':1,'scope':'native Windows host-memory observation; no GPU workload',
    'started_at':datetime.now(timezone.utc).isoformat(),'measurement_source_revision':revision,
    'monitor_source_sha256':source_hash,'test_source_sha256':test_hash,
    'harness_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),'python_version':sys.version.split()[0],
    'initial_windows_memory':before,'trials':[],
    'release_decision':'not evaluated','heldout':'not queried; remains pending',
    'new_gpu_startups':0,'new_inference_requests':0,'configuration_changes':False}

for name,samples,floor,terminate in (('bounded-observation',20,1024,False),
    ('synthetic-high-floor',20,1048576,False),('owned-observer-interruption',60,1024,True)):
    journal = chat/'outputs'/('windows-host-monitor-'+name+'-2026-12-11.jsonl')
    assert not journal.exists()
    command = [sys.executable,'-m','rehearsal.windows_host_monitor','--output',str(journal),
        '--samples',str(samples),'--interval','1','--minimum-headroom-mib',str(floor)]
    started = monotonic()
    process = subprocess.Popen(command,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW)
    row = {'name':name,'requested_samples':samples,'interval_seconds':1,'minimum_headroom_mib':floor,
        'floor_scope':'synthetic policy input above observed total commit limit' if floor==1048576 else 'demonstration observation bound, not a validated model admission budget',
        'owned_child_termination_requested':False}
    try:
        if terminate:
            deadline = monotonic()+15
            while process.poll() is None and monotonic() < deadline:
                if journal.exists():
                    try:
                        if inspect_journal(journal)['sample_count'] >= 3:
                            row['owned_child_termination_requested'] = True
                            process.terminate()
                            break
                    except (ValueError,KeyError,OSError):
                        pass
                sleep(.05)
        stdout,stderr = process.communicate(timeout=45 if not terminate else 5)
        row['direct_child_exit_confirmed'] = True
    except subprocess.TimeoutExpired:
        row['timeout_observed'] = True
        process.terminate()
        stdout,stderr = process.communicate(timeout=5)
        row['direct_child_exit_confirmed'] = True
    row.update({'exit_code':process.returncode,'elapsed_seconds':monotonic()-started,
        'stdout_bytes':len(stdout),'stderr_bytes':len(stderr),'stderr_sha256':sha256(stderr).hexdigest()})
    if journal.exists():
        row['journal'] = inspect_journal(journal)
        row['journal_name'] = journal.name
        rows = [json.loads(line) for line in journal.read_bytes().splitlines()]
        assert rows[0]['implementation_sha256'] == source_hash
    record['trials'].append(row)
    output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(row),flush=True)

record['finished_at'] = datetime.now(timezone.utc).isoformat()
record['monitor_source_unchanged'] = sha256(source.read_bytes()).hexdigest() == source_hash
record['source_clean_after'] = not bool(subprocess.check_output(['C:/Program Files/Git/cmd/git.exe','-c','safe.directory='+root.as_posix(),'-c','core.safecrlf=false','status','--porcelain'],cwd=root,text=True).strip())
record['limitations'] = ['No WSL restart, Windows host loss, power loss, model process integration or automatic workload abort was tested.',
    'The intentionally interrupted child is the newly owned Windows observer only; retained prefix is not full-service recovery.',
    'Native calls and flushes have no hard wall-clock deadline; process waits exclude OS cleanup guarantees.',
    'Scalar host memory points reserve no capacity and attribute no footprint to a model or other application.',
    'Example/synthetic floors do not define or validate an operational GPU admission budget.']
output.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({'source_revision':revision,'trial_report':output.name,'trials':len(record['trials'])}),flush=True)
