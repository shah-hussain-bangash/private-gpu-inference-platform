from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

CHAT = Path(__file__).resolve().parents[1]
PROBE = CHAT/'work/worker-semaphore-probe-2026-12-11-01'
events = PROBE/'cpu-events'
events.mkdir(mode=0o700)
env = dict(os.environ)
env['PYTHONPATH'] = str(PROBE/'hook')+(os.pathsep+env['PYTHONPATH'] if env.get('PYTHONPATH') else '')
env['OWNED_SEMAPHORE_TRACE_DIR'] = str(events)
program = 'import multiprocessing as m,os; s=m.get_context("spawn").Semaphore(1); os._exit(0)'
result = subprocess.run([str(Path.home()/'gpuops-vllm/.venv/bin/python'),'-c',program],env=env,
    capture_output=True,timeout=10)
rows = [json.loads(line) for path in events.glob('*.jsonl') for line in path.read_text().splitlines()]
counts = Counter(row['kind'] for row in rows)
registered = {row['resource_sha256'] for row in rows if row['kind']=='register_sent'}
cleaned = {row['resource_sha256'] for row in rows if row['kind']=='tracker_cleanup_returned'
    and row['visible_named_semaphore'] is False}
assert result.returncode == 0 and registered == cleaned and len(cleaned) == 1
assert counts['hook_loaded'] >= 2 and counts['tracker_cleanup_error'] == 0
assert re.findall(rb'There appear to be (\d+) leaked semaphore objects',result.stderr) == [b'1']
report = {'scope':'real controlled CPU trace-hook positive control, not a vLLM cause or quality result',
    'child_exit_code':result.returncode,'event_counts':dict(counts),'registered_to_cleaned_identity_match':True,
    'registered_names':1,'cleanup_returned_name_absent':True,'warning_counts':[1],
    'hook_source_sha256':sha256((PROBE/'hook/sitecustomize.py').read_bytes()).hexdigest(),
    'stderr_sha256':sha256(result.stderr).hexdigest(),'manual_sem_unlink_calls':0}
(CHAT/'outputs/worker-semaphore-hook-control-2026-12-11.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
