from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

chat = Path(__file__).resolve().parents[1]
root = chat/'work/quality-portfolio'
output = chat/'outputs/cuda-profile-granule-2026-12-11.json'
assert not output.exists()
revision = subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
assert revision == '27d5a9b28fecdce36925d8f5a0a3c160df868e99'
assert not subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True).strip()
names = ('cuda_capability_probe_2026_12_11.py','check_cuda_capability_probe.py',
         'cuda_profile_probe_2026_12_11.py','check_cuda_profile_probe.py','run_cuda_profile_probe.py')
hashes = {name:sha256((chat/'work'/name).read_bytes()).hexdigest() for name in names}
smi = '/usr/lib/wsl/lib/nvidia-smi'
def inventory():
    rows = subprocess.check_output([smi,'--query-gpu=name,driver_version,memory.total,memory.free',
                                     '--format=csv,noheader,nounits'],text=True,timeout=15).strip().splitlines()
    if len(rows) != 1:
        raise ValueError('Require a single-device metadata inventory.')
    name,driver,total,free = (value.strip() for value in rows[0].split(','))
    return {'name':name,'driver_version':driver,'total_mib':int(total),'free_mib':int(free)}
runtime_source = Path('/home/gaming_pc_i9_3080/gpuops-vllm/.venv/lib/python3.12/site-packages/vllm/utils/vmm_driver.py')
runtime_hash = sha256(runtime_source.read_bytes()).hexdigest()
assert runtime_hash == '55a73d05a4f288f6ead506d5f3cef04c63b3f2aba8b277779667d2ca9ebda1f5'
before = inventory()
assert before['free_mib'] >= 1024,'Diagnostic headroom check failed; no allocation attempted.'
started_at,started = datetime.now(timezone.utc).isoformat(),monotonic()
try:
    result = subprocess.run([sys.executable,str(chat/'work/cuda_profile_probe_2026_12_11.py')],
                            capture_output=True,timeout=15)
    probe = json.loads(result.stdout)
    outcome = {'exit_code':result.returncode,'stderr_bytes':len(result.stderr),
               'stderr_sha256':sha256(result.stderr).hexdigest(),'direct_child_exit_confirmed':True}
except subprocess.TimeoutExpired:
    probe = {'probe_status':'failed','failure':{'phase':'subprocess-timeout'},'release_decision':'not evaluated'}
    outcome = {'timeout_seconds':15,'direct_child_kill_wait_completed':True}
elapsed = monotonic()-started
after = inventory()
assert hashes == {name:sha256((chat/'work'/name).read_bytes()).hexdigest() for name in names}
assert sha256(runtime_source.read_bytes()).hexdigest() == runtime_hash
record = {'schema_version':1,'scope':'conditional-RDMA one-granule CUDA allocation/release diagnostic; no model startup',
          'measurement_source_revision':revision,'source_clean_before':True,
          'source_clean_after':not bool(subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True).strip()),
          'installed_allocator_source_sha256':runtime_hash,'script_sha256':hashes,'started_at':started_at,'elapsed_wall_seconds':elapsed,
          'subprocess_wait_timeout_seconds':15,'subprocess_result':outcome,
          'preflight_required_free_mib':1024,'inventory_before':before,'inventory_after':after,'probe':probe,
          'limits':['Headroom snapshots reserve no capacity and include other applications.',
                    'Before/after free-memory differences are not attributable allocation footprint or a peak.',
                    'The subprocess wait deadline excludes OS creation/cleanup guarantees.',
                    'This is not a model-weight/cache-pressure, mapping, inference or recovery acceptance test.']}
with output.open('x',encoding='utf-8') as stream:
    json.dump(record,stream,indent=2,allow_nan=False)
    stream.write('\n')
print(json.dumps(record,indent=2))
raise SystemExit(0 if probe.get('probe_status') == 'completed' else 2)
