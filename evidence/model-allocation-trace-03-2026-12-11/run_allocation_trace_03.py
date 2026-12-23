"""One instrumented local model-startup attempt; no inference or held-out inputs."""
import asyncio
from datetime import datetime,timezone
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic

chat = Path(__file__).resolve().parents[1]
root = chat/'work/quality-portfolio'
sys.path.insert(0,str(root))
from rehearsal.workstation_runner import OwnedVllm,artifact_manifest
from rehearsal.local_acceptance import source_fingerprint

output = chat/'outputs/model-allocation-trace-03-2026-12-11.json'
work = chat/'work/model-allocation-trace-03-runtime'
hook = chat/'work/allocation-trace-03'
assert not output.exists() and not work.exists(),'Refusing reused diagnostic paths.'
revision = subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
assert revision == 'bf1ec5986b42db7435b753316f4ea83584b7cfd4'
assert not subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True).strip()
source_hash = source_fingerprint(root)
prior = json.loads((root/'evidence/cuda-profile-provenance-2026-12-11.json').read_bytes())
for name,digest in prior['frozen_inputs_sha256'].items():
    assert sha256((root/'evaluation'/name).read_bytes()).hexdigest() == digest
policy = json.loads((root/'evaluation/workstation-quality-policy-v1.json').read_bytes())
assert json.loads((root/'evaluation/heldout-review-v2.json').read_bytes())['status'] == 'pending'
settings = policy['settings']
allocator = Path('/home/gaming_pc_i9_3080/gpuops-vllm/.venv/lib/python3.12/site-packages/vllm/utils/vmm_driver.py')
allocator_hash = sha256(allocator.read_bytes()).hexdigest()
assert allocator_hash == '55a73d05a4f288f6ead506d5f3cef04c63b3f2aba8b277779667d2ca9ebda1f5'
scripts = {str(path.relative_to(chat/'work')):sha256(path.read_bytes()).hexdigest()
           for path in (hook/'sitecustomize.py',hook/'check_hook.py',Path(__file__))}
model = Path('/home/gaming_pc_i9_3080/.cache/huggingface/hub/models--Qwen--Qwen2.5-3B-Instruct-AWQ/snapshots')/settings['model_revision']
manifest = artifact_manifest(model)
historical = json.loads((root/'evidence/workstation-attempt-02-report-2026-12-11.json').read_bytes())
assert manifest == historical['model_files'],'Cached model manifest changed.'
smi = '/usr/lib/wsl/lib/nvidia-smi'

def inventory():
    rows = subprocess.check_output([smi,'--query-gpu=name,driver_version,memory.total,memory.used,memory.free,utilization.gpu',
        '--format=csv,noheader,nounits'],text=True,timeout=15).strip().splitlines()
    assert len(rows) == 1
    name,driver,total,used,free,util = [item.strip() for item in rows[0].split(',')]
    processes = subprocess.check_output([smi,'--query-compute-apps=pid','--format=csv,noheader,nounits'],text=True,timeout=15).strip().splitlines()
    return {'name':name,'driver_version':driver,'total_mib':int(total),'used_mib':int(used),
        'free_mib':int(free),'utilization_percent':int(util),'compute_process_count':len(processes),
        'at':datetime.now(timezone.utc).isoformat()}

async def main():
    points = []
    for index in range(5):
        point = inventory()
        points.append(point)
        if point['free_mib'] < point['total_mib']*settings['gpu_memory_utilization'] or point['compute_process_count']:
            raise ValueError('Nominal startup headroom unavailable; no model startup attempted.')
        if index != 4:
            await asyncio.sleep(.5)
    work.mkdir()
    trace = work/'trace'
    trace.mkdir(mode=0o700)
    before_env = {name:os.environ.get(name) for name in ('PYTHONPATH','OWNED_ALLOCATION_TRACE_DIR')}
    os.environ['PYTHONPATH'] = str(hook)
    os.environ['OWNED_ALLOCATION_TRACE_DIR'] = str(trace)
    runtime = OwnedVllm('/home/gaming_pc_i9_3080/gpuops-vllm/.venv/bin/vllm',model,work,settings)
    report = {'schema_version':1,'scope':'instrumented real local model startup only; zero inference requests',
        'started_at':datetime.now(timezone.utc).isoformat(),'measurement_source_revision':revision,
        'source_sha256_before':source_hash,'script_sha256':scripts,'installed_allocator_source_sha256':allocator_hash,
        'model_files':manifest,'settings':{**settings,'dtype':'float16','seed':0,'generation_config':'vllm'},
        'preflight_samples':points,'capacity_reserved':False,'startup_status':'not-started',
        'cooperative_timeout_seconds':300,'startup_poll_budget_seconds':240,
        'fresh_heldout':'not queried; review remains pending','model_requests':0,'load_profiles':0,'recovery_trials':0,
        'release_decision':'not evaluated; this diagnostic cannot approve a release'}
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    started = monotonic()
    try:
        report['startup_status'] = 'starting'
        async with asyncio.timeout(300):
            await runtime.start()
        report['startup_status'] = 'ready-observed'
    except (Exception,asyncio.CancelledError) as error:
        report['startup_status'] = 'cancelled' if isinstance(error,asyncio.CancelledError) else 'failed'
        report['startup_failure_type'] = type(error).__name__
    finally:
        report['startup_phase_seconds'] = monotonic()-started
        cleanup = monotonic()
        try:
            await runtime.stop()
            report['owned_direct_child_cleanup'] = 'confirmed by owned runner wait'
        except (Exception,asyncio.CancelledError) as error:
            report['owned_direct_child_cleanup'] = 'unconfirmed'
            report['cleanup_failure_type'] = type(error).__name__
        finally:
            for name,value in before_env.items():
                if value is None:
                    os.environ.pop(name,None)
                else:
                    os.environ[name] = value
        report['cleanup_phase_seconds'] = monotonic()-cleanup
        report['elapsed_startup_and_cleanup_seconds'] = monotonic()-started
        report['finished_at'] = datetime.now(timezone.utc).isoformat()
        report['trace_processes'] = []
        for number,path in enumerate(sorted(trace.glob('*.jsonl')),1):
            raw = path.read_bytes()
            events = [json.loads(line) for line in raw.splitlines()]
            assert not re.search(rb'/home/|/mnt/|Bearer\s+|GPU-[0-9a-fA-F]{8}-',raw)
            report['trace_processes'].append({'process_label':f'process-{number}','raw_events_sha256':sha256(raw).hexdigest(),
                'events':events})
        log = work/'vllm-start-1.log'
        raw = log.read_bytes() if log.exists() else b''
        text = raw.decode(errors='replace')
        report['private_log'] = {'sha256':sha256(raw).hexdigest(),'bytes':len(raw),
            'oom_marker_count':text.count('GPU driver error 2: out of memory'),
            'trace_write_failure_markers':text.count('Allocation trace write failed.'),
            'sitecustomize_error_markers':text.count('Error in sitecustomize'),
            'leaked_semaphore_warning_markers':len(re.findall(r'There appear to be \d+ leaked semaphore',text))}
        report['inventory_after'] = inventory()
        report['source_sha256_after'] = source_fingerprint(root)
        report['source_unchanged'] = report['source_sha256_after'] == source_hash
        report['allocator_source_unchanged'] = sha256(allocator.read_bytes()).hexdigest() == allocator_hash
        report['scripts_unchanged'] = all(sha256((chat/'work'/name).read_bytes()).hexdigest() == digest for name,digest in scripts.items())
        report['source_clean_after'] = not bool(subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True).strip())
        report['limitations'] = ['Python ctypes-symbol instrumentation changes timing; not an uninstrumented matched comparison.',
            'Observed cuMemCreate calls are limited to intercepted CDLL attribute lookups, at most 256 calls per symbol proxy.',
            'No additional GPU calls are made by the hook; event writes may perturb process timing.',
            'Begin without return/exception, logging failures, caps or absent hooks make observation incomplete.',
            'No cuMemRelease/mapping tracing, per-call free memory, independent process-tree cleanup or full service acceptance.',
            'Shared-device pre/post inventory is not attributable footprint, peak, reserved capacity or allocator fragmentation.',
            'No inference request, baseline/candidate comparison, load/recovery or fresh held-out request occurred.',
            'Readiness, if observed, is startup metadata only and cannot close quality, recovery or production acceptance.']
        output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'startup_status':report['startup_status'],'trace_processes':len(report['trace_processes']),
        'native_create_returns':[row for p in report['trace_processes'] for row in p['events'] if row['event']=='create_return'],
        'cleanup':report['owned_direct_child_cleanup'],'report':output.name},indent=2),flush=True)

asyncio.run(main())
