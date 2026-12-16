"""Strict observed synthetic promotion traffic; not model or enterprise acceptance."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from rehearsal.correlation_audit import canonical, number, read_file
from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.evidence_json import strict_loads
from rehearsal.rollout_probe import PHASES
from rehearsal.trace_gateway import HEX


POLICY = 'synthetic-promotion-traffic-v1'
CALLER = 'promotion-caller-observations.json'
CHECKPOINT = 'promotion-correlation/kind-promotion-phases.progress.jsonl'
OUTCOMES = {'completed','client_timeout','transport_or_protocol_error','incomplete_stream',
            'empty_output','unexpected_event','backend_failure','generation_timeout'} | {
                f'http_{status}' for status in range(100,600)}


def assess(directory):
    directory = Path(directory)
    raw, progress = read_file(directory/CALLER), read_file(directory/CHECKPOINT)
    caller = strict_loads(raw)
    checkpoint = [strict_loads(line) for line in progress.splitlines()]
    dataset, digest, _ = load_dataset(DATASETS['bilingual-holdout-v1'])
    if (type(caller['schema_version']) is not int or caller['schema_version'] != 1
            or caller['scenario'] != 'promotion' or type(caller['caller_loops']) is not int
            or caller['caller_loops'] != 2 or caller['dataset'] != dataset or caller['dataset_sha256'] != digest
            or caller['probed_case_ids'] != ['holdout-source-01-ar','holdout-source-01-en']
            or number(caller['request_timeout_seconds']) != 1.0
            or number(caller['pause_between_pairs_seconds']) != .1):
        raise ValueError('Unsupported promotion workload.')
    phases = caller['phase_elapsed_seconds']
    if tuple(phases) != PHASES['promotion']:
        raise ValueError('Invalid phase inventory.')
    stamps = [number(value) for value in phases.values()]
    if stamps[0] != 0 or stamps != sorted(stamps):
        raise ValueError('Invalid phase ordering.')
    samples = caller['samples']
    if not isinstance(samples,list) or not 0 < len(samples) <= 1000 or not 2 <= len(checkpoint) <= 2002:
        raise ValueError('Invalid bounded request inventory.')
    requests, workers, ids = [], set(), []
    incomplete = incorrect = 0
    languages = {language:dict(attempted=0,completed=0,matched=0) for language in ('en','ar')}
    windows = Counter()
    for pair in samples:
        worker = pair['worker']
        if type(worker) is not int or worker not in (1,2):raise ValueError('Invalid caller worker.')
        workers.add(worker)
        start, end = number(pair['started_seconds']), number(pair['completed_seconds'])
        rows = pair['requests']
        if len(rows) != 2 or {row['language'] for row in rows} != {'en','ar'}:
            raise ValueError('Expected bilingual pairs.')
        for row in rows:
            first, last = number(row['started_seconds']), number(row['completed_seconds'])
            if not start <= first <= last <= end or type(row['exact_match']) is not bool:
                raise ValueError('Invalid request observation.')
            if not isinstance(row['outcome'],str) or row['outcome'] not in OUTCOMES:
                raise ValueError('Invalid request outcome.')
            if row['outcome'] != 'completed' and row['exact_match']:
                raise ValueError('Incomplete request cannot match.')
            diagnostic = row['diagnostic']
            pid = diagnostic['probe_id']
            if not isinstance(pid,str) or not HEX.fullmatch(pid):raise ValueError('Invalid probe identity.')
            ids.append(pid)
            if type(diagnostic['events_dropped']) is not int or diagnostic['events_dropped'] < 0:
                raise ValueError('Invalid diagnostic count.')
            requests.append(dict(worker=worker,**row))
            group = languages[row['language']]
            group['attempted'] += 1
            group['completed'] += row['outcome'] == 'completed'
            group['matched'] += row['outcome'] == 'completed' and row['exact_match']
            window = ('baseline' if first < phases['promotion_requested'] else
                      'promotion' if first < phases['promotion_converged'] else
                      'promoted' if first < phases['switchback_requested'] else
                      'switchback' if first < phases['switchback_converged'] else 'restored')
            windows[window] += 1
        if any(row['outcome'] != 'completed' for row in rows):incomplete += 1
        elif not all(row['exact_match'] for row in rows):incorrect += 1
    computed = dict(sample_pairs=len(samples),incomplete_pairs=incomplete,incorrect_pairs=incorrect,
        correct_pairs=len(samples)-incomplete-incorrect,
        request_outcomes=dict(Counter(row['outcome'] for row in requests)),
        rollback_marker_to_correct_pair_seconds=None)
    metadata = ('schema_version','scenario','dataset','dataset_sha256','request_timeout_seconds')
    checks = dict(
        summary_matches=canonical(caller['summary']) == canonical(computed),
        both_callers_observed=workers == {1,2},
        unique_probe_ids=len(set(ids)) == len(ids),
        diagnostics_complete=all(row['diagnostic']['events_dropped'] == 0 for row in requests),
        checkpoint_writes_succeeded=type(caller.get('checkpoint_write_errors')) is int and caller['checkpoint_write_errors'] == 0,
        checkpoint_complete=(len(checkpoint) == len(requests)+2 and checkpoint[0].get('type') == 'start'
            and checkpoint[-1].get('type') == 'finished' and all(row.get('type') == 'request' for row in checkpoint[1:-1])),
        checkpoint_metadata_matches=all(canonical(checkpoint[0].get(k)) == canonical(caller[k]) for k in metadata),
        checkpoint_requests_match=Counter(map(canonical,requests)) == Counter(canonical({k:v for k,v in row.items() if k != 'type'})
            for row in checkpoint if row.get('type') == 'request'),
        checkpoint_summary_matches=canonical(checkpoint[-1].get('summary')) == canonical(caller['summary']),
        checkpoint_phases_match=canonical(checkpoint[-1].get('phase_elapsed_seconds')) == canonical(phases),
        stable_windows_observed=all(windows[window] > 0 for window in ('baseline','promoted','restored')),
        both_callers_reach_finish=all(any(pair['worker'] == worker and pair['completed_seconds'] >= phases['finished']
                                        for pair in samples) for worker in (1,2)),
        all_requests_complete=incomplete == 0,
        all_completed_outputs_correct=all(row['exact_match'] for row in requests if row['outcome'] == 'completed'),
    )
    return dict(schema_version=1,policy=POLICY,scope=__doc__,decision='allow' if all(checks.values()) else 'block',
                checks=checks,request_count=len(requests),computed_summary=computed,by_language=languages,
                windows_by_request_start=dict(windows),
                input_sha256={CALLER:sha256(raw).hexdigest(),CHECKPOINT:sha256(progress).hexdigest()})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    args = parser.parse_args(argv)
    try:result = assess(args.directory)
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
        print(json.dumps(dict(schema_version=1,policy=POLICY,decision='block',error='invalid_or_unavailable_promotion_input')))
        return 2
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result['decision'] == 'allow' else 1


if __name__ == '__main__':raise SystemExit(main())
