"""Opt-in local attempt receipts; not acceptance evidence or a power-loss guarantee."""
import asyncio
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets

from rehearsal.report_store import checked_output

ROOT = Path(__file__).resolve().parents[1]


def new_journal_directory(path):
    if path is None:
        return None
    directory = checked_output(path, ROOT)
    directory.mkdir(mode=0o700)
    return directory


class WorkloadJournal:
    def __init__(self, path, dataset, digest, planned):
        self.path = checked_output(path, ROOT) if path is not None else None
        self.dataset, self.digest, self.planned = dataset, digest, planned
        self.stream = None
        self.run_id = secrets.token_hex(16)
        self.sequence = self.started = self.finished = 0
        self.in_flight = None
        self.outcomes = Counter()
        self.failed = False

    def emit(self, event, **fields):
        if self.stream is None:
            return
        row = dict(schema_version=1, run_id=self.run_id, sequence=self.sequence,
                   at_utc=datetime.now(timezone.utc).isoformat(), event=event, **fields)
        payload = (json.dumps(row, allow_nan=False, sort_keys=True) + '\n').encode('utf-8')
        try:
            if self.stream.write(payload) != len(payload):
                raise OSError('Incomplete workload journal write.')
            self.stream.flush()
            os.fsync(self.stream.fileno())
        except OSError:
            self.failed = True
            raise
        self.sequence += 1

    def __enter__(self):
        if self.path is not None:
            self.stream = self.path.open('xb', buffering=0)
            try:
                sources = {name: sha256((ROOT / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
                           for name in ('rehearsal/workload_smoke.py', 'rehearsal/workload_journal.py')}
                self.emit('batch_started', scope='synthetic-application-workload-not-release-approval',
                          dataset=self.dataset, dataset_sha256=self.digest, planned=self.planned,
                          source_lf_sha256=sources)
            except BaseException:
                self.stream.close()
                raise
        return self

    def begin(self, case):
        self.emit('attempt_started', case=case['id'], language=case['language'], category=case['category'])
        self.started += 1
        self.in_flight = case['id']

    def finish(self, row):
        self.emit('attempt_finished', **{key: row[key] for key in (
            'case', 'language', 'category', 'http_status', 'outcome', 'exact_match')})
        self.finished += 1
        self.outcomes[row['outcome']] += 1
        self.in_flight = None

    def __exit__(self, kind, error, traceback):
        if self.stream is None:
            return False
        try:
            if not self.failed:
                event = ('batch_finished' if kind is None else 'batch_cancelled'
                         if issubclass(kind, asyncio.CancelledError) else 'batch_interrupted')
                try:
                    self.emit(event, attempts_started=self.started, results_recorded=self.finished,
                              completed=self.outcomes['completed'], outcomes=dict(self.outcomes),
                              in_flight_case=self.in_flight)
                except OSError:
                    if error is None:
                        raise
                    error.add_note('Workload journal terminal receipt could not be persisted.')
        finally:
            try:
                self.stream.close()
            except OSError:
                if error is None:
                    raise
                error.add_note('Workload journal close could not be confirmed.')
        return False
