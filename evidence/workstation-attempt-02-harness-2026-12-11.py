"""Bounded exposed-data GPU rehearsal; never calls the fresh held-out evaluator."""
import asyncio
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

CHAT=Path(__file__).resolve().parents[1]
ROOT=CHAT/'work/quality-portfolio'
sys.path.insert(0,str(ROOT))
from platform_local.gpu_query import pending_query_count,retry_pending_cleanup
from rehearsal.local_acceptance import source_fingerprint
from rehearsal.quality_decision import load_contract,require_baseline_prompt
from rehearsal.workstation_serving import run

output=CHAT/'outputs/gpu-serving-2026-12-11-attempt-02.json'
work=CHAT/'work/gpu-serving-2026-12-11-runtime-02'
sidecar=CHAT/'outputs/gpu-serving-2026-12-11-harness-02.json'
assert not output.exists() and not work.exists() and not sidecar.exists(),'Refusing reused attempt paths.'
policy,freeze=load_contract()
before=json.loads((CHAT/'outputs/gpu-serving-preflight-2026-12-11-attempt-02.json').read_bytes())
revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
assert revision==before['git_revision']=='9cb5699a71d3696694af9143c0794c5740ec8231'
assert before['available_for_owned_rehearsal'] is True
assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
assert json.loads((ROOT/'evaluation/heldout-review-v2.json').read_bytes())['status']=='pending'
smi='/usr/lib/wsl/lib/nvidia-smi'
row=subprocess.check_output([smi,'--query-gpu=memory.total,memory.used,memory.free,utilization.gpu',
    '--format=csv,noheader,nounits'],text=True,timeout=15).strip().split(',')
total,used,free,util=map(lambda value:int(value.strip()),row)
compute=subprocess.check_output([smi,'--query-compute-apps=pid','--format=csv,noheader,nounits'],
    text=True,timeout=15).strip()
assert free>=total*policy['settings']['gpu_memory_utilization'] and not compute,'Current capacity changed; startup blocked.'
metadata={'schema_version':1,'started_at':datetime.now(timezone.utc).isoformat(),
    'source_revision':revision,'source_sha256_before':source_fingerprint(ROOT),
    'scope':'real local GPU; exposed synthetic quality/load; controlled owned inference-worker restarts only',
    'baseline_prompt_reference_before_start':require_baseline_prompt(policy),
    'fresh_heldout_inference':'not invoked; remains pending; no actual label approval',
    'cooperative_budget_seconds':600,'budget_limit':'Cleanup/OS stalls may extend this cooperative budget; not a hard wall-clock guarantee.',
    'startup_capacity':{'total_mib':total,'used_mib':used,'free_mib':free,'utilization_percent':util,
                        'driver_compute_process_count':0,'capacity_reserved':False},
    'existing_services':'not stopped/reconfigured; owned loopback worker and gateway only',
    'report':output.name,'runtime_logs':'new private owned work directory; raw logs not published'}
args=SimpleNamespace(vllm_executable=str(Path.home()/'gpuops-vllm/.venv/bin/vllm'),
    model_dir=str(Path.home()/'.cache/huggingface/hub/models--Qwen--Qwen2.5-3B-Instruct-AWQ/snapshots'/policy['settings']['model_revision']),
    work_dir=str(work),output=output)

async def main():
    try:
        async with asyncio.timeout(600):
            return await run(args)
    finally:
        metadata['retained_telemetry_queries_after_runner']=pending_query_count()
        if pending_query_count():
            try:
                await retry_pending_cleanup()
            except Exception as error:
                metadata['telemetry_retry_failure_type']=type(error).__name__
        metadata['retained_telemetry_queries_after_retry']=pending_query_count()

code=0
try:
    result=asyncio.run(main())
    metadata['runner_completed']=result.get('execution_status')=='completed'
    metadata['source_unchanged']=result.get('source_unchanged')
    code=0 if metadata['runner_completed'] and metadata['source_unchanged'] and not metadata['retained_telemetry_queries_after_retry'] else 1
except (Exception,asyncio.CancelledError,KeyboardInterrupt) as error:
    metadata['runner_completed']=False
    metadata['failure_type']=type(error).__name__
    code=130 if isinstance(error,(asyncio.CancelledError,KeyboardInterrupt)) else 2
finally:
    metadata['finished_at']=datetime.now(timezone.utc).isoformat()
    metadata['harness_exit_code']=code
    metadata['source_sha256_after']=source_fingerprint(ROOT)
    metadata['baseline_prompt_reference_after']=require_baseline_prompt(policy)
    if output.exists():metadata['report_sha256']=sha256(output.read_bytes()).hexdigest()
    sidecar.write_text(json.dumps(metadata,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps(metadata,indent=2),flush=True)
raise SystemExit(code)
