"""Closed CPU fixtures. Descendant launch requires the caller's owned cgroup."""

import re
import sys


TASKS = ('cpu-timer-v1','cpu-descendant-v1')
DESCENDANT = r'''import json,os,select,signal,sys,time
duration=int(sys.argv[1]); token=sys.argv[2]
read_fd,write_fd=os.pipe()
parent_session=os.getsid(0)
child=os.fork()
if child==0:
    os.close(read_fd)
    try:
        os.setsid()
        os.write(write_fd,b'1' if os.getsid(0)!=parent_session else b'0')
        os.close(write_fd)
        time.sleep(duration)
        os._exit(0)
    except BaseException:
        os._exit(126)
os.close(write_fd)
ready=select.select([read_fd],[],[],2)[0] and os.read(read_fd,1)==b'1'
os.close(read_fd)
if not ready:
    try: os.kill(child,signal.SIGTERM)
    except ProcessLookupError: pass
    os.waitpid(child,0)
    os._exit(125)
os.write(1,(json.dumps(dict(task='cpu-descendant-v1',scope_run_id=token,session_changed=True))+'\n').encode())
os._exit(0)
'''


def command(task,duration,run_id):
    if (not isinstance(task,str) or task not in TASKS or type(duration) is not int
            or not (2 if task=='cpu-descendant-v1' else 1)<=duration<=30
            or not isinstance(run_id,str) or not re.fullmatch('[0-9a-f]{32}',run_id)):
        raise ValueError('Unsupported bounded CPU fixture.')
    if task=='cpu-timer-v1':
        return [sys.executable,'-I','-S','-c',f'import time; time.sleep({duration})']
    return [sys.executable,'-I','-S','-c',DESCENDANT,str(duration),run_id]
