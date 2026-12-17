"""Read-only structural inspection of attempt journals; never release approval."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat

from rehearsal.evidence_json import strict_loads

MAX_BYTES = 16 * 1024 * 1024
MAX_LINE = 65536
MAX_RECORDS = 20002
COMMON = {'schema_version', 'run_id', 'sequence', 'at_utc', 'event'}
CASE = {'case', 'language', 'category'}
SOURCES = {'rehearsal/workload_smoke.py', 'rehearsal/workload_journal.py'}
OUTCOMES = {'completed', 'http_error', 'invalid_response', 'transport_error'}


def require(value):
    if not value:
        raise ValueError('Invalid or inconsistent workload journal.')


def bounded_bytes(path):
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NONBLOCK', 0))
    try:
        require(stat.S_ISREG(os.fstat(descriptor).st_mode))
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES)
        return raw
    finally:
        os.close(descriptor)


def exact_keys(row, fields):
    require(isinstance(row, dict) and set(row) == COMMON | fields)


def inspect(path, *, expected_run_id, expected_dataset_sha256):
    require(isinstance(expected_run_id, str) and re.fullmatch('[a-f0-9]{32}', expected_run_id))
    require(isinstance(expected_dataset_sha256, str) and re.fullmatch('[a-f0-9]{64}', expected_dataset_sha256))
    raw = bounded_bytes(path)
    require(raw.count(b'\n') <= MAX_RECORDS)
    lines = raw.split(b'\n')
    require(len(lines[-1]) <= MAX_LINE)
    partial = bool(lines[-1])
    lines.pop()  # Never interpret an unterminated tail as a complete record.
    require(0 < len(lines) <= MAX_RECORDS)
    records = []
    for position, line in enumerate(lines):
        require(0 < len(line) <= MAX_LINE and not line.endswith(b'\r'))
        row = strict_loads(line.decode('utf-8'))
        require(isinstance(row, dict) and COMMON <= set(row) and isinstance(row['event'], str)
                and type(row.get('schema_version')) is int and row['schema_version'] == 1)
        require(row.get('run_id') == expected_run_id and type(row.get('sequence')) is int
                and row['sequence'] == position)
        require(isinstance(row.get('at_utc'), str))
        timestamp = datetime.fromisoformat(row['at_utc'])
        require(timestamp.tzinfo is not None and timestamp.utcoffset() == timedelta(0))
        records.append(row)
    header = records[0]
    exact_keys(header, {'scope', 'dataset', 'dataset_sha256', 'planned', 'source_lf_sha256'})
    require(header['event'] == 'batch_started'
            and header['scope'] == 'synthetic-application-workload-not-release-approval'
            and header['dataset_sha256'] == expected_dataset_sha256
            and isinstance(header['dataset'], str) and 0 < len(header['dataset']) <= 200
            and type(header['planned']) is int and 1 <= header['planned'] <= 10000)
    sources = header['source_lf_sha256']
    require(isinstance(sources, dict) and set(sources) == SOURCES)
    require(all(isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) for value in sources.values()))
    started = finished = matched = 0
    active = terminal = None
    seen = set()
    counts = Counter()
    languages = {lang: dict(starts=0, results=0, completed=0, matched=0) for lang in ('en', 'ar')}
    for row in records[1:]:
        require(terminal is None)
        event = row['event']
        if event == 'attempt_started':
            exact_keys(row, CASE)
            require(active is None and started < header['planned'])
            require(isinstance(row['case'], str) and 0 < len(row['case']) <= 200
                    and row['case'] not in seen)
            require(isinstance(row['language'], str) and row['language'] in languages
                    and row['category'] in ('citation', 'extraction', 'abstention'))
            active = tuple(row[key] for key in ('case', 'language', 'category'))
            seen.add(row['case'])
            started += 1
            languages[row['language']]['starts'] += 1
        elif event == 'attempt_finished':
            exact_keys(row, CASE | {'http_status', 'outcome', 'exact_match'})
            require(active is not None and active == tuple(row[key] for key in ('case', 'language', 'category')))
            outcome, status, correct = row['outcome'], row['http_status'], row['exact_match']
            require(isinstance(outcome, str) and outcome in OUTCOMES and type(correct) is bool)
            require((status is None and outcome == 'transport_error') or
                    (type(status) is int and 100 <= status <= 599 and outcome != 'transport_error'))
            require((outcome not in ('completed', 'invalid_response') or status == 200)
                    and (outcome != 'http_error' or status != 200)
                    and (not correct or outcome == 'completed'))
            finished += 1
            matched += int(correct)
            counts[outcome] += 1
            language = languages[row['language']]
            language['results'] += 1
            language['completed'] += int(outcome == 'completed')
            language['matched'] += int(correct)
            active = None
        elif event in ('batch_finished', 'batch_cancelled', 'batch_interrupted'):
            exact_keys(row, {'attempts_started', 'results_recorded', 'completed', 'outcomes', 'in_flight_case'})
            for key, expected in (('attempts_started', started), ('results_recorded', finished),
                                  ('completed', counts['completed'])):
                require(type(row[key]) is int and row[key] == expected)
            require(isinstance(row['outcomes'], dict)
                    and all(type(value) is int and value > 0 for value in row['outcomes'].values())
                    and row['outcomes'] == dict(counts))
            require(row['in_flight_case'] == (active[0] if active else None))
            if event == 'batch_finished':
                require(active is None and started == finished == header['planned'])
            terminal = event
        else:
            raise ValueError('Invalid or inconsistent workload journal.')
    require(not (terminal and partial))
    status = ('collection_finished' if terminal == 'batch_finished' else 'interrupted'
              if terminal else 'incomplete')
    return dict(schema_version=1, scope='structural-inspection-not-release-approval', release_authority='none',
                status=status, journal_sha256=sha256(raw).hexdigest(), records=len(records),
                partial_tail=partial, terminal=terminal, planned=header['planned'], attempts_started=started,
                results_recorded=finished, completed=counts['completed'], matched=matched,
                outcomes=dict(counts), by_language=languages, unknown_started=started-finished,
                not_started=header['planned']-started)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('journal', type=Path)
    parser.add_argument('--expected-run-id', required=True)
    parser.add_argument('--expected-dataset-sha256', required=True)
    args = parser.parse_args()
    try:
        report = inspect(args.journal, expected_run_id=args.expected_run_id,
                         expected_dataset_sha256=args.expected_dataset_sha256)
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        parser.exit(2, 'Journal inspection refused invalid, unavailable or contradictory evidence.\n')
    print(json.dumps(report, indent=2))
    return int(report['status'] != 'collection_finished')


if __name__ == '__main__':
    raise SystemExit(main())
