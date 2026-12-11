"""Read-only GPU/model/runtime preflight; does not start inference or approve labels."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).parent/'quality-portfolio'
sys.path.insert(0,str(ROOT))
from rehearsal.quality_decision import load_contract
from rehearsal.workstation_provenance import require_baseline_artifacts, require_baseline_runtime, runtime_snapshot

parser = argparse.ArgumentParser()
parser.add_argument('--output',required=True,type=Path)
args = parser.parse_args()
policy,freeze = load_contract()
settings = policy['settings']
executable = Path.home()/'gpuops-vllm/.venv/bin/vllm'
model = Path.home()/'.cache/huggingface/hub/models--Qwen--Qwen2.5-3B-Instruct-AWQ/snapshots'/settings['model_revision']
git = lambda *values:subprocess.check_output(['git',*values],cwd=ROOT,text=True).strip()
report = {'schema_version':1,'captured_at':datetime.now(timezone.utc).isoformat(),
    'scope':'read-only workstation preflight; no model startup, inference or label approval',
    'git_revision':git('rev-parse','HEAD'),'source_clean':not bool(git('status','--porcelain')),
    'model':settings['model'],'model_revision':settings['model_revision'],
    'configured_gpu_memory_utilization':settings['gpu_memory_utilization'],
    'heldout_review_status':json.loads((ROOT/'evaluation/heldout-review-v2.json').read_bytes())['status'],
    'existing_compute_processes_observed':None,'samples':[]}
try:
    files,reference = require_baseline_artifacts(model)
    report['cached_model_matches_archived_manifest'] = True
    report['model_files'] = files
    snapshot = runtime_snapshot(executable)
    require_baseline_runtime(snapshot,reference)
    report['runtime'] = snapshot
    report['runtime_and_hardware_match_archived_reference'] = True
    smi = '/usr/lib/wsl/lib/nvidia-smi'
    processes = subprocess.check_output([smi,'--query-compute-apps=pid,process_name,used_gpu_memory',
        '--format=csv,noheader,nounits'],text=True,timeout=15).strip()
    report['existing_compute_processes_observed'] = len(processes.splitlines()) if processes else 0
    for index in range(5):
        row = subprocess.check_output([smi,'--query-gpu=memory.total,memory.used,memory.free,utilization.gpu',
            '--format=csv,noheader,nounits'],text=True,timeout=15).strip().split(',')
        total,used,free,util = [int(value.strip()) for value in row]
        report['samples'].append({'captured_at':datetime.now(timezone.utc).isoformat(),
            'total_mib':total,'used_mib':used,'free_mib':free,'utilization_percent':util})
        if index < 4:time.sleep(1)
    report['nominal_memory_fraction_mib'] = report['samples'][0]['total_mib']*settings['gpu_memory_utilization']
    report['minimum_observed_free_mib'] = min(row['free_mib'] for row in report['samples'])
    report['available_for_owned_rehearsal'] = (report['source_clean']
        and report['existing_compute_processes_observed'] == 0
        and report['minimum_observed_free_mib'] >= report['nominal_memory_fraction_mib'])
except Exception as error:
    report['preflight_error_type'] = type(error).__name__
    report['available_for_owned_rehearsal'] = False
report['limits'] = ['No GPU capacity is reserved; other applications and WDDM graphics may be active.',
    'Empty compute inventory is an observed driver query, not proof of exclusive GPU ownership.',
    'Headroom is compared to the configured fraction only, not a production capacity/SLO acceptance gate.',
    'Fresh held-out review/run remains pending; this preflight does not authorize final acceptance.']
args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
print(json.dumps({key:report.get(key) for key in ('git_revision','source_clean',
    'cached_model_matches_archived_manifest','runtime_and_hardware_match_archived_reference',
    'existing_compute_processes_observed','minimum_observed_free_mib','nominal_memory_fraction_mib',
    'available_for_owned_rehearsal','preflight_error_type')},indent=2))
raise SystemExit(0 if report['available_for_owned_rehearsal'] else 1)
