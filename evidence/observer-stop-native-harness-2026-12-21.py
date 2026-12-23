"""Native Windows read-only observers; fixed normal/injected stop cases, no WSL/model."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import monotonic, sleep
from unittest.mock import patch
from uuid import uuid4

from rehearsal.report_store import checked_output
from rehearsal.workload_watchdog import NativeHostObserver, ROOT


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run():
    if sys.platform!='win32':
        raise ValueError('Native Windows required.')
    base=Path(os.environ['OBSERVER_NATIVE_EVIDENCE_DIR']).resolve(strict=True)
    checked_output(base/'probe-path-check.json',ROOT)
    folder=base/('observer-stop-'+uuid4().hex)
    folder.mkdir()
    names=('rehearsal/workload_watchdog.py','rehearsal/windows_host_monitor.py','rehearsal/host_monitor_guard.py')
    raw_hashes={name:digest(ROOT/name) for name in names}
    lf_hashes={name:sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for name in names}
    report=dict(schema_version=1,scope='Actual new read-only native observers; injected Python cancellation, not an OS Ctrl-C/model/WSL/kernel trial',
                at_utc=datetime.now(timezone.utc).isoformat(),measured_git_revision=None,
                source_state='Uncommitted working tree at measurement; exact hashes, not a clean measured Git revision',
                source_files_sha256=raw_hashes,source_lf_sha256=lf_hashes,
                probe_harness_sha256=digest(Path(__file__)),results=[],passed=False,release_decision='block',
                notes=['1 MiB floors are observation-only demonstration values, not model admission budgets',
                       'Stop durations are owned-observer cleanup intervals, not worker/service recovery RTO'])
    destination=folder/'summary.json'
    def save():
        with destination.open('w',encoding='utf-8') as stream:
            json.dump(report,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
    save()
    for mode in ('normal','injected-signal-cancellation'):
        owner=NativeHostObserver(folder/(mode+'.jsonl'),1,1,2.5)
        row=dict(mode=mode,passed=False,current_before_stop=False,cancellation_reraised=False)
        try:
            owner.start()
            until=monotonic()+5
            while monotonic()<until:
                signal=owner.check()
                if signal.get('status')=='current-within-observation-bound':
                    row['current_before_stop']=True
                    break
                sleep(.05)
            if not row['current_before_stop']:
                raise RuntimeError('Observer unavailable before stop.')
            child=owner.process
            receipts=[]
            original_wait=child.wait
            def waited(*args,**kwargs):
                result=original_wait(*args,**kwargs)
                receipts.append(result)
                return result
            started=monotonic()
            if mode=='normal':
                with patch.object(child,'wait',side_effect=waited) as waits:
                    row['stop_report']=owner.stop()
                    row['wait_attempts']=waits.call_count
                row['passed']=row['stop_report']['status']=='confirmed'
            else:
                interrupt=KeyboardInterrupt()
                with patch.object(child,'terminate',side_effect=interrupt),\
                     patch.object(child,'wait',side_effect=waited) as waits,\
                     patch.object(child,'kill',wraps=child.kill) as kills:
                    try:
                        owner.stop()
                    except KeyboardInterrupt as error:
                        row['cancellation_reraised']=error is interrupt
                    row['wait_attempts']=waits.call_count
                    row['kill_attempts']=kills.call_count
                row['passed']=row['cancellation_reraised'] and row['wait_attempts']==2 and row['kill_attempts']==1
            row['stop_elapsed_seconds']=round(monotonic()-started,6)
            row['successful_wait_receipts']=len(receipts)
            row['child_exited']=child.poll() is not None
            row['parent_log_closed']=owner.log.closed
            after=owner.check()
            row['guard_after_stop']=dict(status=after.get('status'),reasons=after.get('reasons',[]))
            row['passed']=bool(row['passed'] and receipts and row['child_exited'] and row['parent_log_closed']
                               and row['guard_after_stop']['status']=='hold')
        except (Exception,KeyboardInterrupt,SystemExit) as error:
            row['passed']=False
            row['error_type']=type(error).__name__
        finally:
            # Cleanup is restricted to this newly created observer. Never start a replacement.
            if owner.process is not None and owner.process.poll() is None:
                try:
                    row['rescue_cleanup']=owner.stop()
                except (Exception,KeyboardInterrupt,SystemExit) as error:
                    row['rescue_cleanup_error_type']=type(error).__name__
                row['passed']=False
            if owner.log is not None and not owner.log.closed:
                owner.log.close()
            row['journal_sha256']=digest(owner.path) if owner.path.exists() else None
            row['journal_complete_records']=len(owner.path.read_bytes().splitlines()) if owner.path.exists() else 0
            row['stderr_sha256']=digest(owner.error_path) if owner.error_path.exists() else None
            row['stderr_bytes']=owner.error_path.stat().st_size if owner.error_path.exists() else None
        report['results'].append(row);save()
        if not row['passed']:
            break
    report['source_unchanged_during_probe']=all(digest(ROOT/name)==value for name,value in raw_hashes.items())
    report['passed']=len(report['results'])==2 and all(row['passed'] for row in report['results']) and report['source_unchanged_during_probe']
    save()
    print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    try:
        sys.exit(run())
    except (Exception,KeyboardInterrupt) as error:
        print(json.dumps(dict(passed=False,error_type=type(error).__name__,release_decision='block')))
        sys.exit(2)
