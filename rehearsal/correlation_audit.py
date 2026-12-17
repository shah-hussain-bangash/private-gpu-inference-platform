"""Offline consistency audit of an isolated synthetic CPU correlation snapshot.

This verifies a completed observation, never quality acceptance or timeout causality.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import stat
import sys

from rehearsal.trace_gateway import HEX, PREFIX, filter_records
from rehearsal.evidence_json import strict_loads


MAX_BYTES = 8 * 1024 * 1024


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def read_file(path):
    with path.open('rb') as stream:
        content = stream.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError('Input exceeds audit bound.')
    return content


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError('Invalid timing value.')
    return value


def capture_markers(directory, folder, digests):
    """Bind known failure/interruption markers without exporting their contents.

    Absence supports legacy snapshots; it is not proof of complete collection.
    """
    checks = {}
    for name, key in (('capture-errors.txt', 'capture_error_marker_absent'),
                      ('capture-pending.txt', 'capture_pending_marker_absent')):
        relative = f'{folder}/{name}'
        path = Path(directory) / relative
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            checks[key] = True
            continue
        if not stat.S_ISREG(mode):
            raise ValueError('Invalid capture marker.')
        digests[relative] = hashlib.sha256(read_file(path)).hexdigest()
        checks[key] = False
    return checks


def audit(directory):
    directory = Path(directory)
    digests = {}

    def load(relative, lines=False):
        content = read_file(directory / relative)
        digests[relative] = hashlib.sha256(content).hexdigest()
        if lines:
            return [strict_loads(line) for line in content.decode('utf-8').splitlines()]
        return strict_loads(content)

    caller = load('isolated-stable-observations.json')
    checkpoint = load('isolated-correlation/kind-isolated-phases.progress.jsonl', lines=True)
    if type(caller['schema_version']) is not int or caller['schema_version'] != 1 or caller['scenario'] != 'isolated':
        raise ValueError('Unsupported observation.')
    pairs = caller['samples']
    if not isinstance(pairs, list) or not 0 < len(pairs) <= 1000:
        raise ValueError('Invalid pair inventory.')
    requests, incomplete, incorrect = [], 0, 0
    for pair in pairs:
        rows = pair['requests']
        if len(rows) != 2 or {row['language'] for row in rows} != {'en', 'ar'}:
            raise ValueError('Expected one English and Arabic request per pair.')
        for row in rows:
            if type(row['exact_match']) is not bool or not isinstance(row['outcome'], str):
                raise ValueError('Invalid request outcome.')
            if number(row['completed_seconds']) < number(row['started_seconds']):
                raise ValueError('Request timing reversed.')
        requests.extend(rows)
        if any(row['outcome'] != 'completed' for row in rows):
            incomplete += 1
        elif not all(row['exact_match'] for row in rows):
            incorrect += 1
    computed = dict(sample_pairs=len(pairs), incomplete_pairs=incomplete,
                    incorrect_pairs=incorrect, correct_pairs=len(pairs)-incomplete-incorrect,
                    request_outcomes=dict(Counter(row['outcome'] for row in requests)))
    checks = {'reported_totals_match': all(
        canonical(caller['summary'].get(key)) == canonical(value) for key, value in computed.items())}
    checks['all_requests_complete_and_correct'] = incomplete == incorrect == 0
    ids = [row['diagnostic']['probe_id'] for row in requests]
    if any(not isinstance(pid, str) or not HEX.fullmatch(pid) for pid in ids):
        raise ValueError('Invalid probe ID.')
    checks['unique_probe_ids'] = len(set(ids)) == len(ids)
    checks['stable_success_response_metadata'] = all(
        type(row['diagnostic'].get('status')) is int and row['diagnostic']['status'] == 200
        and row['diagnostic'].get('model_revision') == 'local-stable' for row in requests)
    checks['caller_events_not_dropped'] = all(
        type(row['diagnostic'].get('events_dropped')) is int and row['diagnostic']['events_dropped'] == 0
        for row in requests)
    checks['checkpoint_writes_succeeded'] = type(caller.get('checkpoint_write_errors')) is int and caller['checkpoint_write_errors'] == 0
    checks['checkpoint_start_and_finish'] = (len(checkpoint) == len(requests)+2
        and checkpoint[0].get('type') == 'start' and checkpoint[-1].get('type') == 'finished'
        and all(row.get('type') == 'request' for row in checkpoint[1:-1]))
    checks['checkpoint_metadata_matches'] = bool(checkpoint) and all(
        canonical(checkpoint[0].get(key)) == canonical(caller.get(key))
        for key in ('schema_version','scenario','dataset','dataset_sha256','request_timeout_seconds'))
    fields = ('language','outcome','exact_match','started_seconds','completed_seconds','diagnostic')
    signature = lambda row: canonical({key:row[key] for key in fields})
    checks['checkpoint_requests_match'] = Counter(map(signature, requests)) == Counter(
        signature(row) for row in checkpoint if row.get('type') == 'request')
    checks['checkpoint_final_summary_matches'] = bool(checkpoint) and canonical(
        checkpoint[-1].get('summary')) == canonical(caller['summary'])
    checks.update(capture_markers(directory, 'isolated-correlation', digests))
    trace_files = sorted((directory / 'isolated-correlation').glob('trace-*.json'))
    if not 0 < len(trace_files) <= 16:
        raise ValueError('Missing or excessive trace inventory.')
    index = defaultdict(list)
    rejected, trace_rows = 0, 0
    for path in trace_files:
        trace = load(path.relative_to(directory).as_posix())
        if type(trace['schema_version']) is not int or trace['schema_version'] != 1 or type(trace['rejected_or_overflow_rows']) is not int or trace['rejected_or_overflow_rows'] < 0:
            raise ValueError('Invalid trace metadata.')
        filtered = filter_records(PREFIX + canonical(row) for row in trace['records'])
        rejected += trace['rejected_or_overflow_rows'] + filtered['rejected_or_overflow_rows']
        for row in filtered['records']:
            index[(row['probe_id'],row['component'],row['event'])].append(row)
            trace_rows += 1
    checks['trace_export_not_truncated'] = rejected == 0 and not any(key[2] == 'trace.limit_reached' for key in index)
    checks['one_gateway_receipt_per_request'] = all(len(index[(pid,'gateway','request.received')]) == 1 for pid in ids)
    checks['one_upstream_receipt_per_request'] = all(len(index[(pid,'upstream','request.received')]) == 1 for pid in ids)
    joined = 0
    for row in requests:
        diagnostic = row['diagnostic']
        observations = index[(diagnostic['probe_id'],'gateway','gateway.observation')]
        if (len(observations) == 1 and isinstance(diagnostic.get('request_id'), str)
            and HEX.fullmatch(diagnostic['request_id'])
            and observations[0].get('request_id') == diagnostic['request_id']
            and observations[0].get('outcome') == row['outcome']):
            joined += 1
    checks['gateway_response_ids_and_outcomes_match'] = joined == len(requests)
    latencies = sorted((row['completed_seconds']-row['started_seconds'])*1000
                       for row in requests if row['outcome'] == 'completed')
    percentile = lambda q: round(latencies[math.ceil(len(latencies)*q)-1], 4) if latencies else None
    return {'schema_version':1, 'scope':'Offline isolated CPU fixture consistency; not release acceptance or timeout repair.',
            'passed':all(checks.values()), 'checks':checks, 'computed_summary':computed,
            'requests':len(requests), 'unique_probe_ids':len(set(ids)), 'trace_rows':trace_rows,
            'rejected_trace_rows':rejected, 'gateway_ids_and_outcomes_matched':joined,
            'completed_request_latency_ms':{'method':'nearest rank','p50':percentile(.5),'p95':percentile(.95),'max':percentile(1)},
            'input_sha256':digests}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args(argv)
    try:
        result = audit(args.directory)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
        print(json.dumps({'schema_version':1,'passed':False,'error':'invalid_or_unavailable_audit_input'}))
        return 2
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
