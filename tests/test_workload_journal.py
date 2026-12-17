"""Owned temporary journals, authored cases and mock HTTP; no serving workload."""
import asyncio
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from rehearsal import workload_journal as journal, workload_smoke as smoke
from test_workload_failure_accounting import CASES


class WorkloadJournalTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.path = self.directory / 'attempts.jsonl'
        self.calls = 0

    def records(self):
        return [json.loads(line) for line in self.path.read_text(encoding='utf-8').splitlines()]

    async def collect(self, *, cancel_at=None, fail_at=None, interrupt_at=None, observe=False):
        def handler(request):
            self.calls += 1
            if observe:
                self.assertEqual(self.records()[-1]['event'], 'attempt_started')
            if self.calls == cancel_at:
                raise asyncio.CancelledError()
            if self.calls == interrupt_at:
                raise RuntimeError('PRIVATE-error')
            if self.calls == fail_at:
                raise httpx.ReadTimeout('PRIVATE-error')
            return httpx.Response(200, json={'result': '46'},
                headers={'X-Request-ID': 'PRIVATE-receipt', 'X-Model-Revision': 'PRIVATE-revision'})
        with patch.object(smoke, 'load_dataset', return_value=('authored', 'a' * 64, [CASES[0], CASES[3]])):
            async with httpx.AsyncClient(base_url='http://mock', transport=httpx.MockTransport(handler),
                                         headers={'Authorization': 'PRIVATE-credential'}) as client:
                return await smoke.run_workload(client, journal_path=self.path)

    async def test_completed_run_retains_order_and_sanitized_results(self):
        result = await self.collect(observe=True)
        rows = self.records()
        self.assertEqual([row['event'] for row in rows], ['batch_started', 'attempt_started',
            'attempt_finished', 'attempt_started', 'attempt_finished', 'batch_finished'])
        self.assertEqual([row['sequence'] for row in rows], list(range(6)))
        self.assertEqual(len({row['run_id'] for row in rows}), 1)
        self.assertEqual(rows[0]['planned'], 2)
        self.assertEqual(rows[0]['dataset_sha256'], 'a' * 64)
        self.assertEqual(len(rows[0]['source_lf_sha256']), 2)
        self.assertEqual(rows[-1]['results_recorded'], 2)
        self.assertEqual(result['attempted'], 2)
        self.assertNotIn('PRIVATE', self.path.read_text(encoding='utf-8'))

    async def test_cancellation_retains_previous_result_and_unknown_inflight_attempt(self):
        with self.assertRaises(asyncio.CancelledError):
            await self.collect(cancel_at=2)
        rows = self.records()
        self.assertEqual(self.calls, 2)
        self.assertEqual(rows[-1]['event'], 'batch_cancelled')
        self.assertEqual(rows[-1]['attempts_started'], 2)
        self.assertEqual(rows[-1]['results_recorded'], 1)
        self.assertEqual(rows[-1]['completed'], 1)
        self.assertEqual(rows[-1]['in_flight_case'], CASES[3]['id'])
        self.assertNotIn('batch_finished', [row['event'] for row in rows])

    async def test_transport_failure_is_a_finished_failed_attempt_not_cancelled(self):
        result = await self.collect(fail_at=1)
        rows = self.records()
        self.assertEqual(rows[2]['outcome'], 'transport_error')
        self.assertIsNone(rows[2]['http_status'])
        self.assertEqual(rows[-1]['event'], 'batch_finished')
        self.assertEqual(rows[-1]['outcomes'], {'transport_error': 1, 'completed': 1})
        self.assertEqual(result['exact_matches'], 1)

    async def test_existing_journal_is_preserved_before_any_request(self):
        self.path.write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            await self.collect()
        self.assertEqual(self.path.read_bytes(), b'original')
        self.assertEqual(self.calls, 0)

    def test_source_checkout_destination_is_refused(self):
        source = self.directory / 'source'; source.mkdir()
        with patch.object(journal, 'ROOT', source), self.assertRaises(ValueError):
            journal.WorkloadJournal(source / 'receipt.jsonl', 'authored', 'a' * 64, 2)
        self.assertFalse((source / 'receipt.jsonl').exists())

    async def test_header_sync_failure_stops_before_requests(self):
        with patch.object(journal.os, 'fsync', side_effect=OSError('PRIVATE')):
            with self.assertRaises(OSError):
                await self.collect()
        self.assertEqual(self.calls, 0)

    async def test_start_marker_sync_failure_prevents_submission(self):
        with patch.object(journal.os, 'fsync', side_effect=[None, OSError('PRIVATE')]):
            with self.assertRaises(OSError):
                await self.collect()
        self.assertEqual(self.calls, 0)
        self.assertNotIn('batch_finished', [row['event'] for row in self.records()])

    async def test_result_sync_failure_stops_next_request_and_success_terminal(self):
        with patch.object(journal.os, 'fsync', side_effect=[None, None, OSError('PRIVATE')]):
            with self.assertRaises(OSError):
                await self.collect()
        self.assertEqual(self.calls, 1)
        self.assertNotIn('batch_finished', [row['event'] for row in self.records()])

    async def test_terminal_sync_failure_preserves_cancellation_with_a_note(self):
        with patch.object(journal.os, 'fsync', side_effect=[None, None, OSError('PRIVATE')]):
            with self.assertRaises(asyncio.CancelledError) as raised:
                await self.collect(cancel_at=1)
        self.assertEqual(self.calls, 1)
        self.assertTrue(any('could not be persisted' in note for note in raised.exception.__notes__))
        self.assertNotIn('PRIVATE', str(raised.exception.__notes__))

    async def test_success_terminal_sync_failure_prevents_returning_a_report(self):
        with patch.object(journal.os, 'fsync', side_effect=[None, None, None, None, None, OSError('PRIVATE')]):
            with self.assertRaises(OSError):
                await self.collect()
        self.assertEqual(self.calls, 2)

    async def test_unexpected_exception_retains_interruption_without_raw_details(self):
        with self.assertRaises(RuntimeError):
            await self.collect(interrupt_at=1)
        rows = self.records()
        self.assertEqual(rows[-1]['event'], 'batch_interrupted')
        self.assertEqual(rows[-1]['attempts_started'], 1)
        self.assertEqual(rows[-1]['results_recorded'], 0)
        self.assertNotIn('PRIVATE', self.path.read_text(encoding='utf-8'))

    async def test_standalone_entry_passes_explicit_journal_path(self):
        client = MagicMock(); client.__aenter__ = AsyncMock(return_value=object())
        client.__aexit__ = AsyncMock(return_value=False)
        with patch.object(smoke.httpx, 'AsyncClient', return_value=client), \
                patch.object(smoke, 'run_workload', AsyncMock(return_value={})) as collect, \
                patch.dict(smoke.os.environ, {'LOCAL_GATEWAY_TOKEN': 'PRIVATE-test'}):
            await smoke.run(SimpleNamespace(origin='http://127.0.0.1:8000', journal=self.path))
        self.assertEqual(collect.await_args.kwargs['journal_path'], self.path)


if __name__ == '__main__':
    unittest.main()
