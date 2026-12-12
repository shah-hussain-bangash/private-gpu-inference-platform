"""Restore the existing CPU demo from its existing checkout/database after interruption."""
from datetime import datetime,timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys

chat = Path(__file__).resolve().parents[1]
root = chat/'work/private-gpu-inference-platform'
db = chat/'work/interface-demo.sqlite'
target = chat/'outputs/dashboard-interruption-03-private-backup'
assert db.is_file() and not target.exists()
with socket.socket() as probe:
    assert probe.connect_ex(('127.0.0.1',8000)) != 0,'Existing listener returned; do not replace it.'
revision = subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
target.mkdir(mode=0o700)
retained = []
for path in (db,Path(str(db)+'-wal'),Path(str(db)+'-shm')):
    if path.is_file():
        shutil.copy2(path,target/path.name)
        retained.append({'name':path.name,'bytes':path.stat().st_size,'sha256':sha256(path.read_bytes()).hexdigest()})
env = dict(os.environ)
env['PLATFORM_DEMO_OPERATIONS_DB'] = str(db)
log = (chat/'work/interface-demo-restored-03.log').open('xb')
process = subprocess.Popen([sys.executable,'-m','uvicorn','rehearsal.operations_demo:create_app','--factory',
    '--host','127.0.0.1','--port','8000'],cwd=root,env=env,stdout=log,stderr=log,start_new_session=True)
log.close()
record = {'at':datetime.now(timezone.utc).isoformat(),'source_revision':revision,
    'app':'rehearsal.operations_demo:create_app','port':8000,'database':'existing interface-demo.sqlite',
    'private_backup_files':retained,'process_pid':process.pid,'credentials_changed':False,
    'scope':'CPU dashboard restart only; no GPU worker, database restore or migration requested'}
(chat/'outputs/dashboard-restored-03-private.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({'spawned':True,'source_revision':revision,'retained_database_files':len(retained),'port':8000}))
