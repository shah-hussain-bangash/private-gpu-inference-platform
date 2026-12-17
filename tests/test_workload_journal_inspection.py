"""Owned local journals and adversarial copies; no network/model/release admission."""
import asyncio
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal import inspect_workload_journal as reader
from rehearsal.workload_journal import WorkloadJournal

DIGEST = 'a' * 64


class WorkloadJournalInspectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'attempts.jsonl'
        self.write_journal()

    def write_journal(self, *, cancelled=False, wrong=False, transport=False):
        self.path.unlink(missing_ok=True)
        journal = WorkloadJournal(self.path, 'authored', DIGEST, 2)
        try:
            with journal:
                for language in ('en', 'ar'):
                    case = dict(id=language+'-1', language=language, category='citation')
                    journal.begin(case)
                    if cancelled and language == 'ar':
                        raise asyncio.CancelledError()
                    journal.finish(dict(case=case['id'], language=language, category='citation',
                                        http_status=None if transport else 200,
                                        outcome='transport_error' if transport else 'completed',
                                        exact_match=not (wrong or transport)))
        except asyncio.CancelledError:
            pass
        self.run_id = journal.run_id

    def rows(self):
        return [json.loads(line) for line in self.path.read_text(encoding='utf-8').splitlines()]

    def save(self, rows):
        self.path.write_text(''.join(json.dumps(row)+'\n' for row in rows), encoding='utf-8', newline='\n')

    def inspect(self, **kwargs):
        return reader.inspect(self.path, expected_run_id=kwargs.get('run_id', self.run_id),
                              expected_dataset_sha256=kwargs.get('digest', DIGEST))

    def test_finished_collection_counts_and_original_bytes_are_preserved(self):
        before = self.path.read_bytes()
        result = self.inspect()
        self.assertEqual(result['status'], 'collection_finished')
        self.assertEqual((result['attempts_started'], result['results_recorded'], result['matched']), (2, 2, 2))
        self.assertEqual(result['by_language']['ar'], dict(starts=1, results=1, completed=1, matched=1))
        self.assertEqual(result['release_authority'], 'none')
        self.assertEqual(self.path.read_bytes(), before)

    def test_finished_wrong_answers_are_not_a_quality_approval(self):
        self.write_journal(wrong=True)
        result = self.inspect()
        self.assertEqual(result['status'], 'collection_finished')
        self.assertEqual((result['completed'], result['matched']), (2, 0))
        self.assertEqual(result['release_authority'], 'none')
        self.write_journal(transport=True)
        result = self.inspect()
        self.assertEqual(result['status'], 'collection_finished')
        self.assertEqual((result['completed'], result['matched']), (0, 0))
        self.assertEqual(result['outcomes'], {'transport_error': 2})

    def test_cancelled_collection_retains_unknown_started_case(self):
        self.write_journal(cancelled=True)
        result = self.inspect()
        self.assertEqual(result['status'], 'interrupted')
        self.assertEqual((result['results_recorded'], result['unknown_started'], result['not_started']), (1, 1, 0))
        self.assertEqual(result['by_language']['ar']['completed'], 0)

    def test_missing_terminal_and_partial_tail_never_count_as_finished(self):
        rows = self.rows()
        self.save(rows[:2])
        raw = self.path.read_bytes() + b'{"event":"batch_finished"'
        self.path.write_bytes(raw)
        result = self.inspect()
        self.assertEqual(result['status'], 'incomplete')
        self.assertTrue(result['partial_tail'])
        self.assertEqual((result['results_recorded'], result['unknown_started']), (0, 1))
        self.assertEqual(self.path.read_bytes(), raw)

    def test_expected_identity_must_match(self):
        for kwargs in (dict(run_id='b'*32), dict(digest='b'*64), dict(run_id=True), dict(digest='bad')):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.inspect(**kwargs)

    def test_schema_sequence_run_and_timestamp_corruption_is_rejected(self):
        original = self.rows()
        for key, value in (('schema_version', True), ('sequence', True), ('sequence', 9),
                           ('run_id', 'b'*32), ('at_utc', '2026-12-17T00:00:00')):
            rows = deepcopy(original); rows[1][key] = value; self.save(rows)
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.inspect()

    def test_orphan_duplicate_overlapping_or_mismatched_cases_are_rejected(self):
        original = self.rows()
        variants = []
        rows = deepcopy(original); rows[2]['case'] = 'other'; variants.append(rows)
        rows = deepcopy(original); rows[1]['language'] = []; variants.append(rows)
        rows = deepcopy(original); rows[3]['case'] = rows[1]['case']; variants.append(rows)
        rows = deepcopy(original); rows[2] = deepcopy(rows[1]); rows[2]['sequence'] = 2; variants.append(rows)
        rows = deepcopy(original); rows[1] = deepcopy(rows[2]); rows[1]['sequence'] = 1; variants.append(rows)
        for rows in variants:
            self.save(rows)
            with self.subTest(rows=variants.index(rows)), self.assertRaises(ValueError):
                self.inspect()

    def test_contradictory_result_types_and_http_outcomes_are_rejected(self):
        original = self.rows()
        for changes in ({'exact_match': 1}, {'http_status': 200.0}, {'outcome': 'transport_error'},
                        {'http_status': None}, {'outcome': 'http_error'},
                        {'outcome': 'invalid_response', 'exact_match': True}):
            rows = deepcopy(original); rows[2].update(changes); self.save(rows)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.inspect()

    def test_terminal_counts_cannot_invent_results_or_hide_inflight(self):
        original = self.rows()
        for changes in ({'results_recorded': True}, {'completed': 3}, {'outcomes': {'completed': True}},
                        {'in_flight_case': 'other'}, {'attempts_started': 3}):
            rows = deepcopy(original); rows[-1].update(changes); self.save(rows)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.inspect()
        rows = deepcopy(original); rows.pop(4); rows[-1]['sequence'] = 4; self.save(rows)
        with self.assertRaises(ValueError):
            self.inspect()

    def test_ambiguous_json_and_data_after_terminal_are_rejected(self):
        original = self.path.read_bytes()
        for raw in (original.replace(b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1', 1),
                    original.replace(b'"planned": 2', b'"planned": NaN', 1), original + b'partial',
                    original + json.dumps(self.rows()[-1]).encode() + b'\n'):
            self.path.write_bytes(raw)
            with self.subTest(raw=raw[:30]), self.assertRaises(ValueError):
                self.inspect()

    def test_byte_line_and_record_limits_are_enforced(self):
        for name, value in (('MAX_BYTES', 10), ('MAX_LINE', 10), ('MAX_RECORDS', 2)):
            with patch.object(reader, name, value), self.subTest(name=name), self.assertRaises(ValueError):
                self.inspect()

    def test_cli_exit_codes_and_invalid_input_output_are_unambiguous(self):
        args = ['inspect_workload_journal', str(self.path), '--expected-run-id', self.run_id,
                '--expected-dataset-sha256', DIGEST]
        self.write_journal(wrong=True); args[3] = self.run_id
        output = io.StringIO()
        with patch('sys.argv', args), redirect_stdout(output):
            self.assertEqual(reader.main(), 0)
        self.assertEqual(json.loads(output.getvalue())['release_authority'], 'none')
        self.save(self.rows()[:2])
        with patch('sys.argv', args), redirect_stdout(io.StringIO()):
            self.assertEqual(reader.main(), 1)
        self.path.write_text('PRIVATE-invalid', encoding='utf-8')
        error = io.StringIO()
        with patch('sys.argv', args), redirect_stderr(error), self.assertRaises(SystemExit) as raised:
            reader.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn('PRIVATE', error.getvalue())


if __name__ == '__main__':
    unittest.main()
