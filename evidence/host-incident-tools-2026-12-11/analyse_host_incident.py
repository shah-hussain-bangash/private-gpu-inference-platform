"""Arithmetic over sanitised host observations; no workload or release authority."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys


def memory(limit,charge):
    if type(limit) is not int or type(charge) is not int or limit <= 0 or not 0 <= charge <= limit:
        raise ValueError('Invalid commit observation.')
    return {'commit_limit_bytes':limit,'commit_charge_bytes':charge,
        'remaining_commit_bytes':limit-charge,'remaining_commit_mib':(limit-charge)/(1024**2),
        'commit_percent':100*charge/limit}


def analyse(record):
    historical = []
    for event in record['exhaustion_events']:
        system = event['system']
        row = memory(system['SystemCommitLimit'],system['SystemCommitCharge'])
        row.update({'event_at_utc':event['event_at_utc'],'raw_xml_sha256':event['raw_xml_sha256'],
            'notification_to_event_seconds':(datetime.fromisoformat(event['event_at_utc'])-
                datetime.fromisoformat(event['exhaustion_notification_at_utc'])).total_seconds()})
        historical.append(row)
    current = []
    if record['current_counters']['status'] == 'read':
        for point in record['current_counters']['samples']:
            row = memory(point['commit limit'],point['committed bytes'])
            row['at_utc'] = point['at_utc']
            current.append(row)
    return {'schema_version':1,'scope':'host-event arithmetic; no inference or release decision',
        'historical_commit_observations':historical,'post_incident_commit_points':current,
        'minimum_post_incident_headroom_bytes':min((row['remaining_commit_bytes'] for row in current),default=None),
        'finding':'host commit pressure recorded' if historical else 'no exhaustion record in supplied observation',
        'restart_cause':'unconfirmed','earlier_gpu_cache_oom_cause':'unresolved',
        'model_attributable_memory':'not measured','memory_leak':'not established',
        'release_decision':'not evaluated','startup_authorization':'none; post-incident points cannot authorize a retry'}


def main():
    try:
        raw = Path(sys.argv[1]).read_bytes()
        result = analyse(json.loads(raw))
        result['input_observation_sha256'] = sha256(raw).hexdigest()
        payload = json.dumps(result,indent=2,allow_nan=False)
    except (OSError,ValueError,KeyError,TypeError,IndexError):
        print('Host observation could not be analysed.',file=sys.stderr)
        return 2
    print(payload)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
