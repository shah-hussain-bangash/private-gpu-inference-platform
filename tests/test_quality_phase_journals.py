"""Owned local phase files, mocked HTTP/control actions; no model or live release."""
import asyncio
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from rehearsal import quality_cycle as cycle, workload_journal as journal, workload_smoke as smoke
from rehearsal.inspect_workload_journal import inspect
from test_workload_failure_accounting import CASES
from test_quality_cycle_inputs import report


def response(value):
    return httpx.Response(200, json=value, request=httpx.Request('GET', 'http://mock'))


class QualityPhaseJournalTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.destination = self.directory / 'new-run'
        self.calls = 0

    async def trial(self, *, cancel_at=None, fail_phase=None, terminal_failure=False,
                    wrong_post=False, enabled=True):
        self.operator = MagicMock()
        self.operator.get = AsyncMock(side_effect=[response(dict(active='stable', generation=4, canary=None, approval=None)),
            response(dict(active='candidate', generation=6, previous='stable', canary=None, approval=None)),
            response(dict(active='stable', generation=7, canary=None))])
        self.operator.post = AsyncMock(side_effect=[response(dict(validation=dict(passed=True, revision='candidate'),
                state=dict(active='stable', generation=5, canary=None,
                           approval=dict(passed=True, revision='candidate')))),
            response(dict(active='candidate', generation=6, previous='stable', canary=None, approval=None)),
            response(dict(active='stable', generation=7, canary=None))])
        def handler(request):
            self.calls += 1
            if self.calls == cancel_at:
                raise asyncio.CancelledError()
            post = self.calls > 2
            return httpx.Response(200, json={'result': 'wrong' if post and wrong_post else '46'},
                headers={'X-Request-ID': str(self.calls), 'X-Model-Revision': 'candidate' if post else 'stable'})
        async def collect(client, **kwargs):
            path = kwargs.get('journal_path')
            if path is not None and path.stem == fail_phase:
                failures = [None] * 5 + [OSError('PRIVATE')] if terminal_failure else OSError('PRIVATE')
                with patch.object(journal.os, 'fsync', side_effect=failures):
                    return await smoke.run_workload(client, **kwargs)
            return await smoke.run_workload(client, **kwargs)
        with patch.object(smoke, 'load_dataset', return_value=('authored', 'a'*64, [CASES[0], CASES[3]])), \
                patch.object(cycle, 'run_workload', side_effect=collect):
            async with httpx.AsyncClient(base_url='http://mock', transport=httpx.MockTransport(handler)) as client:
                return await cycle.release(self.operator, client, 'candidate', dict(en='1', ar='1'),
                    journal_directory=self.destination if enabled else None)

    def inspect_phase(self, phase):
        path = self.destination / (phase+'.jsonl')
        header = json.loads(path.read_bytes().splitlines()[0])
        return inspect(path, expected_run_id=header['run_id'], expected_dataset_sha256='a'*64), header['run_id']

    async def test_success_keeps_separate_inspectable_phase_journals(self):
        result = await self.trial()
        baseline, first_id = self.inspect_phase('baseline')
        post, second_id = self.inspect_phase('post-promotion')
        self.assertTrue(result['passed'])
        self.assertEqual(self.calls, 4)
        self.assertNotEqual(first_id, second_id)
        self.assertEqual((baseline['status'], post['status']), ('collection_finished', 'collection_finished'))
        self.assertEqual((baseline['matched'], post['matched']), (2, 2))
        self.assertEqual(self.operator.post.await_count, 2)

    async def test_cancelled_baseline_keeps_unknown_attempt_and_no_release_action(self):
        with self.assertRaises(asyncio.CancelledError):
            await self.trial(cancel_at=2)
        baseline, _ = self.inspect_phase('baseline')
        self.assertEqual((baseline['status'], baseline['unknown_started']), ('interrupted', 1))
        self.assertEqual(baseline['results_recorded'], 1)
        self.operator.post.assert_not_awaited()
        self.assertFalse((self.destination/'post-promotion.jsonl').exists())

    async def test_cancelled_post_probe_propagates_without_automatic_rollback(self):
        with self.assertRaises(asyncio.CancelledError):
            await self.trial(cancel_at=3)
        post, _ = self.inspect_phase('post-promotion')
        self.assertEqual((post['status'], post['unknown_started']), ('interrupted', 1))
        self.assertEqual(self.operator.post.await_count, 2)
        self.assertEqual(self.calls, 3)

    async def test_baseline_persistence_failure_prevents_release_actions(self):
        with self.assertRaises(OSError):
            await self.trial(fail_phase='baseline')
        self.assertEqual(self.calls, 0)
        self.operator.post.assert_not_awaited()

    async def test_post_header_persistence_failure_uses_confirmed_rollback(self):
        result = await self.trial(fail_phase='post-promotion')
        self.assertFalse(result['passed'])
        self.assertTrue(result['rolled_back'])
        self.assertEqual(self.calls, 2)
        self.assertEqual(self.operator.post.await_count, 3)
        self.assertNotIn('PRIVATE', str(result))

    async def test_post_terminal_write_failure_cannot_become_release_success(self):
        result = await self.trial(fail_phase='post-promotion', terminal_failure=True)
        self.assertFalse(result['passed'])
        self.assertTrue(result['rolled_back'])
        self.assertEqual(self.calls, 4)
        # A complete-looking file cannot prove the final sync succeeded.
        post, _ = self.inspect_phase('post-promotion')
        self.assertEqual(post['status'], 'collection_finished')
        self.assertEqual(post['release_authority'], 'none')

    async def test_wrong_post_answers_remain_recorded_and_trigger_rollback(self):
        result = await self.trial(wrong_post=True)
        self.assertFalse(result['passed'])
        self.assertTrue(result['rolled_back'])
        post, _ = self.inspect_phase('post-promotion')
        self.assertEqual((post['completed'], post['matched']), (2, 0))

    async def test_existing_destination_and_missing_parent_are_refused_before_network(self):
        self.destination.mkdir(); original = self.destination/'owned'; original.write_bytes(b'original')
        with self.assertRaises(FileExistsError):
            await self.trial()
        self.operator.get.assert_not_awaited()
        self.assertEqual(original.read_bytes(), b'original')
        self.destination = self.directory/'absent'/'run'
        with self.assertRaises(FileNotFoundError):
            await self.trial()
        self.operator.get.assert_not_awaited()
        self.assertEqual(self.calls, 0)

    async def test_checkout_destination_is_refused_before_network(self):
        source = self.directory/'source'; source.mkdir(); self.destination = source/'run'
        with patch.object(journal, 'ROOT', source), self.assertRaises(ValueError):
            await self.trial()
        self.assertFalse(self.destination.exists())
        self.operator.get.assert_not_awaited()

    async def test_without_option_no_phase_directory_is_created(self):
        result = await self.trial(enabled=False)
        self.assertTrue(result['passed'])
        self.assertFalse(self.destination.exists())

    def args(self, candidate=None):
        return SimpleNamespace(origin='http://127.0.0.1:8000', fixture=True, minimum_en='1', minimum_ar='1',
            candidate=candidate, journal_directory=self.destination, minimum_citation=None,
            minimum_extraction=None, minimum_abstention=None)

    async def test_observation_entry_uses_one_observation_journal(self):
        client = MagicMock(); client.__aenter__ = AsyncMock(return_value=object())
        client.__aexit__ = AsyncMock(return_value=False)
        with patch.object(cycle.httpx, 'AsyncClient', return_value=client), \
                patch.object(cycle, 'run_workload', AsyncMock(return_value=report())) as collect, \
                patch.dict(cycle.os.environ, {'LOCAL_GATEWAY_TOKEN': 'PRIVATE-app'}):
            result = await cycle.run(self.args())
        self.assertTrue(result['passed'])
        self.assertEqual(collect.await_args.kwargs['journal_path'], self.destination/'observation.jsonl')

    async def test_candidate_entry_passes_explicit_phase_directory(self):
        client = MagicMock(); client.__aenter__ = AsyncMock(return_value=object())
        client.__aexit__ = AsyncMock(return_value=False)
        with patch.object(cycle.httpx, 'AsyncClient', return_value=client), \
                patch.object(cycle, 'release', AsyncMock(return_value=dict(passed=True))) as release, \
                patch.dict(cycle.os.environ, {'LOCAL_GATEWAY_TOKEN': 'PRIVATE-app', 'LOCAL_RELEASE_TOKEN': 'PRIVATE-ops'}):
            await cycle.run(self.args(candidate='candidate'))
        self.assertEqual(release.await_args.kwargs['journal_directory'], self.destination)


if __name__ == '__main__':
    unittest.main()
