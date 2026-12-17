"""Observe Windows host commit in a flushed journal; never launch or approve a workload."""

import argparse
import ctypes as c
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import secrets
import sys
import time
import os

from rehearsal.evidence_json import strict_loads
from rehearsal.report_store import checked_output


SOURCE_ROOT = Path(__file__).resolve().parents[1]
MIB = 1024**2


class PerformanceInformation(c.Structure):
    _fields_ = [('cb',c.c_uint32)] + [(name,c.c_size_t) for name in (
        'CommitTotal','CommitLimit','CommitPeak','PhysicalTotal','PhysicalAvailable',
        'SystemCache','KernelTotal','KernelPaged','KernelNonpaged','PageSize')] + [
            (name,c.c_uint32) for name in ('HandleCount','ProcessCount','ThreadCount')]


def checked_memory(values):
    names = ('commit_limit_bytes','commit_charge_bytes','physical_total_bytes','physical_available_bytes')
    if any(type(values.get(name)) is not int or values[name] < 0 for name in names):
        raise ValueError('Invalid host memory observation.')
    if (values['commit_limit_bytes'] == 0 or values['physical_total_bytes'] == 0
            or values['commit_charge_bytes'] > values['commit_limit_bytes']
            or values['physical_available_bytes'] > values['physical_total_bytes']):
        raise ValueError('Invalid host memory observation.')
    result = {name:values[name] for name in names}
    result['remaining_commit_bytes'] = result['commit_limit_bytes']-result['commit_charge_bytes']
    return result


def sample_windows():
    if sys.platform != 'win32' or c.sizeof(c.c_void_p) != 8:
        raise OSError('Native Windows x64 is required.')
    # Resolve the fixed OS library through System32, not a project/current-directory DLL.
    library = c.WinDLL('psapi.dll',use_last_error=True,winmode=0x800)
    query = library.GetPerformanceInfo
    query.argtypes,query.restype = [c.POINTER(PerformanceInformation),c.c_uint32],c.c_int32
    info = PerformanceInformation()
    info.cb = c.sizeof(info)
    if not query(c.byref(info),info.cb) or info.PageSize == 0:
        raise OSError('Windows host memory query failed.')
    return checked_memory({'commit_limit_bytes':info.CommitLimit*info.PageSize,
        'commit_charge_bytes':info.CommitTotal*info.PageSize,
        'physical_total_bytes':info.PhysicalTotal*info.PageSize,
        'physical_available_bytes':info.PhysicalAvailable*info.PageSize})


def checked_config(samples,interval,minimum_headroom_mib):
    if (type(samples) is not int or not 1 <= samples <= 3600
            or type(interval) not in (int,float) or not math.isfinite(interval) or not .1 <= interval <= 60
            or (samples-1)*interval > 3600
            or type(minimum_headroom_mib) is not int or not 1 <= minimum_headroom_mib <= 1024**2):
        raise ValueError('Invalid bounded monitor configuration.')


def persist(stream,row):
    stream.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
    stream.flush()
    os.fsync(stream.fileno())


def observe(stream, *, samples,interval,minimum_headroom_mib,sampler=sample_windows,
            sleep=time.sleep,write=persist,run_id=None):
    checked_config(samples,interval,minimum_headroom_mib)
    if run_id is None:
        run_id = secrets.token_hex(16)
    if not isinstance(run_id,str) or not re.fullmatch('[0-9a-f]{32}',run_id):
        raise ValueError('Invalid observer correlation identity.')
    def emit(event,**fields):
        write(stream,{'schema_version':2,'run_id':run_id,'event':event,
            'at_utc':datetime.now(timezone.utc).isoformat(),**fields})
    emit('header',requested_samples=samples,interval_seconds=interval,
        minimum_headroom_mib=minimum_headroom_mib,
        implementation_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        scope='host-memory observation only; no workload launch/termination or release authority',
        flush_policy='flush and fsync each record; not a power-loss or host-survival guarantee')
    count,outcome,code = 0,'samples-completed',0
    for index in range(samples):
        try:
            if index:
                sleep(interval)
            measurement_started_at = datetime.now(timezone.utc).isoformat()
            values = checked_memory(sampler())
        except KeyboardInterrupt:
            outcome,code = 'cancelled',130
            break
        except Exception as error:
            emit('measurement-error',sample_index=index+1,error_type=type(error).__name__)
            outcome,code = 'measurement-failed',2
            break
        breached = values['remaining_commit_bytes'] < minimum_headroom_mib*MIB
        emit('sample',sample_index=index+1,memory=values,headroom_breached=breached,
             measurement_started_at_utc=measurement_started_at)
        count += 1
        if breached:
            outcome,code = 'headroom-breach',1
            break
    # Persistence errors propagate immediately; never claim a terminal record was retained.
    emit('terminal',outcome=outcome,samples_written=count,exit_code=code,
        release_decision='not evaluated',workload_authority='none')
    return code


def utc_time(value):
    if not isinstance(value,str):
        raise ValueError('Invalid UTC timestamp.')
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
        raise ValueError('Invalid UTC timestamp.')
    return stamp


def read_journal(path):
    """Validate one bounded byte snapshot; v1 replay remains separate from v2 live use."""
    with Path(path).open('rb') as stream:
        raw = stream.read(8*1024*1024+1)
    if len(raw) > 8*1024*1024:
        raise ValueError('Journal exceeds inspection bound.')
    lines = raw.splitlines(keepends=True)
    partial = bool(lines and not lines[-1].endswith(b'\n'))
    if partial:
        lines.pop()  # A torn final write is an incomplete tail, never a completed observation.
    rows = [strict_loads(line) for line in lines]
    if (not rows or not all(isinstance(row,dict) for row in rows)
            or rows[0].get('event') != 'header'
            or type(rows[0].get('schema_version')) is not int or rows[0]['schema_version'] not in (1,2)):
        raise ValueError('Missing monitor header.')
    header = rows[0]
    version = header['schema_version']
    previous_time = None
    if version == 2:
        if (not isinstance(header.get('run_id'),str) or not re.fullmatch('[0-9a-f]{32}',header['run_id'])
                or not isinstance(header.get('implementation_sha256'),str)
                or not re.fullmatch('[0-9a-f]{64}',header['implementation_sha256'])):
            raise ValueError('Invalid live journal identity.')
        previous_time = utc_time(header.get('at_utc'))
    checked_config(header['requested_samples'],header['interval_seconds'],header['minimum_headroom_mib'])
    samples,terminal,error_seen = [],None,False
    for row in rows[1:]:
        if terminal is not None or type(row.get('schema_version')) is not int or row['schema_version'] != version:
            raise ValueError('Invalid journal ordering.')
        if version == 2:
            stamp = utc_time(row.get('at_utc'))
            if row.get('run_id') != header['run_id'] or stamp < previous_time:
                raise ValueError('Invalid live identity or clock ordering.')
            previous_time = stamp
        if row['event'] == 'sample':
            if (error_seen or type(row['sample_index']) is not int or row['sample_index'] != len(samples)+1
                    or len(samples) >= header['requested_samples']):
                raise ValueError('Invalid journal sample sequence.')
            if version == 2:
                started = utc_time(row.get('measurement_started_at_utc'))
                preceding = utc_time(samples[-1]['at_utc'] if samples else header['at_utc'])
                if not preceding <= started <= stamp:
                    raise ValueError('Invalid measurement clock ordering.')
            values = checked_memory(row['memory'])
            if (type(row['memory'].get('remaining_commit_bytes')) is not int
                    or row['memory']['remaining_commit_bytes'] != values['remaining_commit_bytes']):
                raise ValueError('Invalid derived headroom.')
            if row['headroom_breached'] is not (values['remaining_commit_bytes'] < header['minimum_headroom_mib']*MIB):
                raise ValueError('Invalid journal headroom flag.')
            if samples and samples[-1]['headroom_breached']:
                raise ValueError('Observation continued after breach.')
            samples.append(row)
        elif row['event'] == 'measurement-error':
            if (error_seen or type(row['sample_index']) is not int or row['sample_index'] != len(samples)+1
                    or (samples and samples[-1]['headroom_breached'])):
                raise ValueError('Invalid measurement-error sequence.')
            error_seen = True
        elif row['event'] == 'terminal':
            outcome = row.get('outcome')
            if type(row.get('samples_written')) is not int or row['samples_written'] != len(samples):
                raise ValueError('Terminal count mismatch.')
            breach = bool(samples and samples[-1]['headroom_breached'])
            expected = {'samples-completed':0,'headroom-breach':1,'measurement-failed':2,'cancelled':130}
            if (outcome not in expected or type(row.get('exit_code')) is not int or row['exit_code'] != expected[outcome]
                    or row.get('release_decision') != 'not evaluated' or row.get('workload_authority') != 'none'
                    or (outcome == 'samples-completed' and (len(samples) != header['requested_samples'] or breach or error_seen))
                    or (outcome == 'headroom-breach' and (not breach or error_seen))
                    or (outcome == 'measurement-failed' and not error_seen)
                    or (outcome == 'cancelled' and (breach or error_seen or len(samples) >= header['requested_samples']))):
                raise ValueError('Invalid terminal observation.')
            terminal = row
        else:
            raise ValueError('Unknown journal event.')
    return raw,rows,header,samples,terminal,partial


def inspect_journal(path):
    raw,rows,header,samples,terminal,partial = read_journal(path)
    return {'schema_version':1,'journal_sha256':sha256(raw).hexdigest(),'complete_records':len(rows),
        'sample_count':len(samples),'partial_tail':partial,
        'observation_status':'terminal-recorded' if terminal and not partial else 'incomplete',
        'terminal_outcome':terminal['outcome'] if terminal and not partial else None,
        'minimum_observed_commit_headroom_bytes':min((r['memory']['remaining_commit_bytes'] for r in samples),default=None),
        'release_decision':'not evaluated','workload_authority':'none'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--samples',type=int,default=20)
    parser.add_argument('--interval',type=float,default=1)
    parser.add_argument('--run-id',help='Optional caller-pinned correlation nonce; not authentication.')
    parser.add_argument('--minimum-headroom-mib',type=int,required=True,
                        help='Explicit observation bound only; not a validated GPU admission budget.')
    args = parser.parse_args(argv)
    try:
        checked_config(args.samples,args.interval,args.minimum_headroom_mib)
        destination = checked_output(args.output,SOURCE_ROOT)
        with destination.open('x',encoding='utf-8',newline='\n') as stream:
            code = observe(stream,samples=args.samples,interval=args.interval,
                           minimum_headroom_mib=args.minimum_headroom_mib,run_id=args.run_id)
        print(json.dumps(inspect_journal(destination),allow_nan=False))
        return code
    except KeyboardInterrupt:
        print('Host monitor interrupted; inspect retained journal prefix.',file=sys.stderr)
        return 130
    except (OSError,ValueError,KeyError,TypeError):
        print('Host monitor could not retain a complete observation.',file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
