"""Controlled CPU warning/automatic-cleanup observation; never delete existing resources."""
import argparse
import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import json
import multiprocessing.resource_tracker as tracker
import os
from pathlib import Path
import re
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
args = parser.parse_args()
if os.name != 'posix':
    raise SystemExit('This controlled observation requires POSIX/WSL.')
if args.output.exists():
    raise SystemExit('Refusing to overwrite an earlier observation.')

def snapshot():
    entries = list(Path('/dev/shm').iterdir())
    return {'visible_entries':len(entries),'visible_named_semaphores':sum(path.name.startswith('sem.') for path in entries)}

source = Path(tracker.__file__).read_bytes()
lines = source.decode().splitlines()
report = {'schema_version':1,'captured_at':datetime.now(timezone.utc).isoformat(),
    'scope':'one deliberately abrupt CPU-child exit and installed tracker observation; not vLLM root-cause or GPU recovery evidence',
    'python_version':sys.version.split()[0],
    'resource_tracker_source':{'module':'multiprocessing.resource_tracker','sha256':sha256(source).hexdigest(),
        'warning_line':next(index+1 for index,line in enumerate(lines) if "warnings.warn('resource_tracker: There appear" in line),
        'cleanup_call_line':next(index+1 for index,line in enumerate(lines) if '_CLEANUP_FUNCS[rtype](name)' in line),
        'semaphore_cleanup_function':tracker._CLEANUP_FUNCS['semaphore'].__name__},
    'before':snapshot(),'fixture':{},'existing_resources_manually_deleted':False}

async def main():
    program = ('import multiprocessing as m,json,os,sys; '
        's=m.get_context("spawn").Semaphore(1); '
        'print(json.dumps({"name":s._semlock.name}),flush=True); '
        'sys.stdin.readline(); os._exit(0)')
    child = await asyncio.create_subprocess_exec(sys.executable,'-c',program,
        stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE,
        start_new_session=True)
    owned_path = None
    try:
        line = await asyncio.wait_for(child.stdout.readline(),5)
        name = json.loads(line)['name']
        if not isinstance(name,str) or not re.fullmatch(r'/mp-[a-zA-Z0-9_]+',name):
            raise ValueError('Unexpected fixture semaphore identity.')
        owned_path = Path('/dev/shm')/('sem.'+name[1:])
        report['fixture']['name_sha256'] = sha256(name.encode()).hexdigest()
        report['fixture']['named_semaphore_visible_before_exit'] = owned_path.exists()
        report['during'] = snapshot()
        _,stderr = await asyncio.wait_for(child.communicate(input=b'exit\n'),5)
        # The child deliberately bypasses finalizers; its own resource tracker
        # attempts normal automatic unlink. The parent never calls sem_unlink.
        warning_counts = [int(value) for value in re.findall(rb'There appear to be (\d+) leaked semaphore objects',stderr)]
        report['fixture'].update({'child_exit_code':child.returncode,
            'reported_semaphore_warning_counts':warning_counts,
            'tracker_named_cleanup_error_lines':len(re.findall(rb'resource_tracker: [\'\"]',stderr)),
            'owned_name_absent_after_communicate':not owned_path.exists(),
            'stderr_sha256':sha256(stderr).hexdigest(),
            'parent_manual_sem_unlink_calls':0,
            'timeout_seconds_per_phase':5})
        report['condition_demonstrated'] = (report['fixture']['named_semaphore_visible_before_exit']
            and child.returncode == 0 and warning_counts == [1] and not owned_path.exists()
            and report['fixture']['tracker_named_cleanup_error_lines'] == 0)
    finally:
        if child.returncode is None:
            child.kill()  # This newly created test PID only; no process discovery/group signalling.
            await asyncio.wait_for(child.wait(),5)
        report['after'] = snapshot()
        if owned_path is not None:
            report['fixture']['owned_name_absent_at_final_snapshot'] = not owned_path.exists()

code = 0
try:
    asyncio.run(main())
    code = 0 if report.get('condition_demonstrated') else 1
except (Exception,asyncio.CancelledError) as error:
    report['error_type'] = type(error).__name__
    report['condition_demonstrated'] = False
    code = 2
report['finished_at'] = datetime.now(timezone.utc).isoformat()
report['exit_code'] = code
report['limits'] = ['The CPU child deliberately bypasses finalizers; this is not a reproduction of the vLLM cause.',
    'Current namespace counts do not prove every process/namespace/unnamed semaphore is clean.',
    'Automatic unlink in this fixture does not authenticate or retroactively verify the prior GPU tracker outcome.',
    'Original GPU warnings remain retained; no warning suppression, package change, model inference or existing-service change.']
args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
raise SystemExit(code)
