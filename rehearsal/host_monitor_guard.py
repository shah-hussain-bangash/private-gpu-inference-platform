"""Fail-closed freshness signal for an owned observer; no workload or release authority."""

from datetime import datetime, timezone
from hashlib import sha256
import math
import re

from rehearsal.windows_host_monitor import read_journal, utc_time


def assess(path, *, expected_run_id,expected_implementation_sha256,expected_floor_mib,
           observer_alive,max_age_seconds,now=None,minimum_physical_mib=None):
    """Caller supplies independently pinned identity/policy and owned-handle liveness."""
    if (not isinstance(expected_run_id,str) or not re.fullmatch('[0-9a-f]{32}',expected_run_id)
            or not isinstance(expected_implementation_sha256,str)
            or not re.fullmatch('[0-9a-f]{64}',expected_implementation_sha256)
            or type(expected_floor_mib) is not int or not 1 <= expected_floor_mib <= 1024**2
            or type(max_age_seconds) not in (int,float) or not math.isfinite(max_age_seconds)
            or not .1 <= max_age_seconds <= 60):
        raise ValueError('Invalid expected observation contract.')
    if minimum_physical_mib is not None and (type(minimum_physical_mib) is not int
                                            or not 1<=minimum_physical_mib<=1024**2):
        raise ValueError('Invalid physical-memory observation contract.')
    now = datetime.now(timezone.utc) if now is None else now
    if not isinstance(now,datetime) or now.utcoffset() is None or now.utcoffset().total_seconds() != 0:
        raise ValueError('An aware UTC check time is required.')
    result = {'schema_version':1,'status':'hold','reasons':[],
        'checked_at_utc':now.isoformat(),'release_decision':'not evaluated','workload_authority':'none'}
    if observer_alive is not True:
        result['reasons'].append('observer-not-confirmed-running')
    try:
        raw,rows,header,samples,terminal,partial = read_journal(path)
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        result['reasons'].append('journal-missing-or-invalid')
        return result
    result['journal_sha256'] = sha256(raw).hexdigest()
    result['sample_count'] = len(samples)
    if header['schema_version'] != 2:
        result['reasons'].append('unbound-legacy-protocol')
    if header.get('run_id') != expected_run_id:
        result['reasons'].append('run-identity-mismatch')
    if header.get('implementation_sha256') != expected_implementation_sha256:
        result['reasons'].append('implementation-mismatch')
    if header['minimum_headroom_mib'] != expected_floor_mib:
        result['reasons'].append('observation-floor-mismatch')
    if partial:
        result['reasons'].append('partial-tail')
    if terminal is not None:
        result['reasons'].append('observer-terminal-recorded')
    if len(samples) >= header['requested_samples']:
        result['reasons'].append('observation-budget-exhausted')
    if any(row['event']=='measurement-error' for row in rows):
        result['reasons'].append('measurement-error-recorded')
    if not samples:
        result['reasons'].append('no-complete-sample')
    elif header['schema_version'] == 2:
        latest = samples[-1]
        if minimum_physical_mib is not None:
            result['minimum_physical_mib'] = minimum_physical_mib
            result['latest_physical_available_bytes'] = latest['memory']['physical_available_bytes']
            if latest['memory']['physical_available_bytes'] < minimum_physical_mib*1024**2:
                result['reasons'].append('physical-floor-breach')
        # Age the start of the query, not the later write time: a stalled query cannot look fresh.
        age = (now-utc_time(latest['measurement_started_at_utc'])).total_seconds()
        result['latest_measurement_age_seconds'] = age
        if age < 0 or utc_time(latest['at_utc']) > now:
            result['reasons'].append('future-clock-observation')
        elif age > max_age_seconds:
            result['reasons'].append('stale-observation')
        if latest['headroom_breached']:
            result['reasons'].append('headroom-breach')
    if not result['reasons']:
        result['status'] = 'current-within-observation-bound'
    return result
