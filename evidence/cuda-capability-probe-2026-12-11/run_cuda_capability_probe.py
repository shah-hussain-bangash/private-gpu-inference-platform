from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

chat = Path(__file__).resolve().parents[1]
root = chat/'work/quality-portfolio'
script = chat/'work/cuda_capability_probe_2026_12_11.py'
output = chat/'outputs/cuda-capability-query-2026-12-11.json'
assert not output.exists()
revision = subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
assert revision == '8f18c72405efb85dab34ffb9b02db76945a57d97'
assert not subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True).strip()
digest = sha256(script.read_bytes()).hexdigest()
started_at = datetime.now(timezone.utc).isoformat()
started = monotonic()
try:
    result = subprocess.run([sys.executable,str(script)],capture_output=True,timeout=15)
    report = json.loads(result.stdout)
    subprocess_result = {'exit_code':result.returncode,'stderr_bytes':len(result.stderr),
                         'stderr_sha256':sha256(result.stderr).hexdigest()}
except subprocess.TimeoutExpired:
    report = {'probe_status':'failed','failure':{'phase':'subprocess-timeout'},'release_decision':'not evaluated'}
    subprocess_result = {'timeout_seconds':15,'completed_output_available':False}
elapsed = monotonic()-started
assert sha256(script.read_bytes()).hexdigest() == digest
clean_after = not subprocess.check_output(['git','status','--porcelain'],cwd=root,text=True).strip()
record = {'schema_version':1,'scope':'one real query-only driver probe; no model startup/allocation trial',
          'measurement_source_revision':revision,'source_clean_before':True,'source_clean_after':clean_after,
          'probe_source_sha256':digest,'started_at':started_at,'elapsed_wall_seconds':elapsed,
          'subprocess_wait_timeout_seconds':15,'subprocess_result':subprocess_result,'probe':report,
          'limits':['The subprocess wait deadline excludes OS process-creation/cleanup guarantees.',
                    'Probe success is capability metadata, not worker readiness or release acceptance.']}
with output.open('x',encoding='utf-8') as stream:
    json.dump(record,stream,indent=2,allow_nan=False)
    stream.write('\n')
print(json.dumps(record,indent=2))
raise SystemExit(0 if report.get('probe_status') == 'completed' else 2)
