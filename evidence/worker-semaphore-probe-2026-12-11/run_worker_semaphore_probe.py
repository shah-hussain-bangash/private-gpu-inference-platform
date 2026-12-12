"""One instrumented owned GPU worker startup/shutdown; no inference or benchmark."""
import asyncio
from collections import Counter,defaultdict
from datetime import datetime,timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

CHAT = Path(__file__).resolve().parents[1]
ROOT = CHAT/'work/quality-portfolio'
PROBE = CHAT/'work/worker-semaphore-probe-2026-12-11-01'
OUTPUT = CHAT/'outputs/worker-semaphore-trace-2026-12-11.json'
EVENTS = PROBE/'gpu-events'
WORK = PROBE/'worker-runtime'
sys.path.insert(0,str(ROOT))
from rehearsal.local_acceptance import source_fingerprint
from rehearsal.quality_decision import load_contract
from rehearsal.workstation_runner import OwnedVllm

assert not OUTPUT.exists() and not EVENTS.exists() and not WORK.exists(),'Refusing reused attempt paths.'
control = json.loads((CHAT/'outputs/worker-semaphore-hook-control-2026-12-11.json').read_bytes())
assert control['registered_to_cleaned_identity_match'] is True
hook = PROBE/'hook/sitecustomize.py'
assert sha256(hook.read_bytes()).hexdigest() == control['hook_source_sha256']
preflight = json.loads((CHAT/'outputs/worker-semaphore-probe-preflight-2026-12-11.json').read_bytes())
assert preflight['available_for_owned_rehearsal'] is True
assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
policy,freeze = load_contract()
EVENTS.mkdir(mode=0o700)
model = Path.home()/'.cache/huggingface/hub/models--Qwen--Qwen2.5-3B-Instruct-AWQ/snapshots'/policy['settings']['model_revision']
runtime = OwnedVllm(Path.home()/'gpuops-vllm/.venv/bin/vllm',model,WORK,policy['settings'])
original_env = {key:os.environ.get(key) for key in ('PYTHONPATH','OWNED_SEMAPHORE_TRACE_DIR')}
report = {'schema_version':1,'started_at':datetime.now(timezone.utc).isoformat(),
    'source_revision':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
    'source_sha256':source_fingerprint(ROOT),
    'scope':'instrumented real local GPU worker startup/shutdown only; zero inference requests, not quality/load/RTO measurement',
    'hook_source_sha256':sha256(hook.read_bytes()).hexdigest(),
    'settings':policy['settings'],'budget_seconds':300,'worker_ready_observed':False,'errors':{},
    'before_visible_named_semaphores':len(list(Path('/dev/shm').glob('sem.*'))),
    'instrumentation':'temporary owned-child PYTHONPATH/sitecustomize wrappers; original operations called; no installed-file/warning-filter changes'}

async def main():
    os.environ['PYTHONPATH'] = str(PROBE/'hook')+(os.pathsep+original_env['PYTHONPATH'] if original_env['PYTHONPATH'] else '')
    os.environ['OWNED_SEMAPHORE_TRACE_DIR'] = str(EVENTS)
    try:
        try:
            async with asyncio.timeout(300):
                await runtime.start()
                report['worker_ready_observed'] = True
                rows = [json.loads(line) for path in EVENTS.glob('*.jsonl') for line in path.read_text().splitlines()]
                report['api_process_hook_observed'] = any(row['kind']=='hook_loaded' and row['pid']==runtime.process.pid for row in rows)
                report['during_visible_named_semaphores'] = len(list(Path('/dev/shm').glob('sem.*')))
                print('Owned instrumented worker ready; stopping only its process group.',flush=True)
        except (Exception,asyncio.CancelledError) as error:
            report['errors']['startup'] = {'type':type(error).__name__}
        finally:
            try:
                await runtime.stop()
            except (Exception,asyncio.CancelledError) as error:
                report['errors']['owned_stop'] = {'type':type(error).__name__}
        await asyncio.sleep(1)  # Allow tracker output to settle; not a service timing measurement.
    finally:
        for key,value in original_env.items():
            if value is None:os.environ.pop(key,None)
            else:os.environ[key] = value

asyncio.run(main())
rows = sorted([json.loads(line) for path in EVENTS.glob('*.jsonl') for line in path.read_text().splitlines()],
    key=lambda row:row['at_ns'])
aliases = {}
for row in rows:
    aliases.setdefault(row['pid'],'process-'+str(len(aliases)+1))
start = rows[0]['at_ns'] if rows else 0
report['events'] = [{key:value for key,value in row.items() if key not in ('pid','at_ns')}
    | {'process':aliases[row['pid']],'relative_seconds':round((row['at_ns']-start)/1e9,6)} for row in rows]
report['event_counts'] = dict(Counter(row['kind'] for row in rows))
grouped = defaultdict(list)
for row in report['events']:
    if row['resource_sha256']:grouped[row['resource_sha256']].append(row)
report['resources'] = [{'resource_sha256':key,'event_counts':dict(Counter(row['kind'] for row in values)),
    'creator_stacks':[row['stack'] for row in values if row['kind']=='register_sent'],
    'cleanup_returned_name_absent':any(row['kind']=='tracker_cleanup_returned' and row['visible_named_semaphore'] is False for row in values)}
    for key,values in grouped.items()]
log = (WORK/'vllm-start-1.log').read_bytes() if (WORK/'vllm-start-1.log').exists() else b''
report['private_log_sha256'] = sha256(log).hexdigest()
report['semaphore_warning_counts'] = [int(value) for value in re.findall(rb'There appear to be (\d+) leaked semaphore objects',log)]
report['named_cleanup_error_lines_observed'] = len(re.findall(rb'resource_tracker: [\'\"]',log))
report['after_visible_named_semaphores'] = len(list(Path('/dev/shm').glob('sem.*')))
report['traced_processes_present_after'] = sum(Path('/proc',str(pid)).exists() for pid in aliases)
report['private_trace_file_hashes'] = [sha256(path.read_bytes()).hexdigest() for path in sorted(EVENTS.glob('*.jsonl'))]
report['source_unchanged'] = report['source_sha256'] == source_fingerprint(ROOT)
report['finished_at'] = datetime.now(timezone.utc).isoformat()
report['inference_requests_sent'] = 0
report['limits'] = ['Instrumentation may perturb startup/shutdown; no performance/quality/recovery claims.',
    'Wrapped calls are observed, not an exhaustive audit of every possible registration path.',
    'Hashed identities/process aliases correlate this run only; original uninstrumented identities remain unknown.',
    'No manual shared-memory unlink; only the unchanged owned-worker stop implementation sends signals.',
    'No installed-package patch, warning suppression, existing-service restart, deployment or final held-out run.']
OUTPUT.write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps({key:report[key] for key in ('source_revision','worker_ready_observed','errors','event_counts',
    'semaphore_warning_counts','named_cleanup_error_lines_observed','after_visible_named_semaphores',
    'traced_processes_present_after','source_unchanged','inference_requests_sent','resources')},indent=2),flush=True)
raise SystemExit(0 if report['worker_ready_observed'] and not report['errors'] and report['source_unchanged'] else 1)
