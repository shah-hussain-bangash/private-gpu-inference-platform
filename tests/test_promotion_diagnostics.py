"""Promotion caller diagnostics are synthetic and do not accept a release."""

import asyncio
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from rehearsal.rollout_probe import PHASES, capture, run
from rehearsal.trace_gateway import HEADER


class PromotionDiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    def test_retained_timeout_is_still_incomplete_without_invented_attribution(self):
        folder = Path(__file__).resolve().parents[1]/'evidence/promotion-timeout-49469133951'
        root = folder.parents[1]
        ledger = json.loads((root/'evidence/promotion-diagnostics-provenance-2026-12-15.json').read_text())
        for name, digest in ledger['files_sha256'].items():
            self.assertEqual(sha256((root/name).read_bytes()).hexdigest(),digest)
        caller = json.loads((folder/'promotion-caller-observations.json').read_text())
        summary = json.loads((folder/'promotion-caller-summary.json').read_text())
        rows = [row for pair in caller['samples'] for row in pair['requests']]
        failed = [row for row in rows if row['outcome']!='completed']
        self.assertEqual(len(rows),272)
        self.assertEqual(Counter(row['outcome'] for row in rows),{'completed':271,'client_timeout':1})
        self.assertEqual(summary['request_count'],len(rows))
        self.assertEqual(summary['request_outcomes'],caller['summary']['request_outcomes'])
        self.assertEqual(caller['summary']['incomplete_pairs'],1)
        self.assertEqual(caller['summary']['correct_pairs'],135)
        self.assertEqual(summary['windows']['restored']['overlapping_correct_pairs'],45)
        self.assertEqual(summary['windows']['restored']['overlapping_pairs'],46)
        self.assertEqual(len(failed),1)
        self.assertEqual(failed[0]['language'],'ar')
        self.assertFalse(failed[0]['exact_match'])
        self.assertGreater(failed[0]['started_seconds'],caller['phase_elapsed_seconds']['switchback_converged'])
        self.assertAlmostEqual(failed[0]['completed_seconds']-failed[0]['started_seconds'],1.0028,places=4)
        self.assertNotIn('diagnostic',failed[0])

    async def test_two_callers_retain_timeout_diagnostics_and_matching_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            phase, ready, progress = [Path(folder)/name for name in ('phase.json','ready','progress.jsonl')]
            origin = time.monotonic()
            phase.write_text(json.dumps(dict.fromkeys(PHASES['promotion'], origin)))
            seen = []

            def handler(request):
                seen.append(request.headers.get(HEADER))
                prompt = json.loads(request.content)['messages'][0]['content']
                if prompt == 'PRIVATE-ARABIC':
                    raise httpx.ConnectTimeout('PRIVATE-EXCEPTION')
                return httpx.Response(200, headers={'content-type':'text/event-stream','x-request-id':'a'*32,'x-model-revision':'local-stable'},
                    content=b'data: {"type":"delta","delta":"expected"}\n\ndata: {"type":"completed"}\n\n')

            probes = [('en','PRIVATE-ENGLISH','expected'),('ar','PRIVATE-ARABIC','expected')]
            cases = [dict(id='holdout-source-01-'+lang,language=lang,prompt=prompt,expected=answer)
                     for lang,prompt,answer in probes]
            async with httpx.AsyncClient(base_url='http://fixture',transport=httpx.MockTransport(handler)) as client:
                with patch('rehearsal.rollout_probe.load_dataset',return_value=('fixture','b'*64,cases)):
                    result = await capture(client,phase_file=phase,ready_file=ready,scenario='promotion',
                                           workers=2,checkpoint_file=progress)
            rows = [row for pair in result['samples'] for row in pair['requests']]
            self.assertEqual(result['summary']['request_outcomes'],{'completed':2,'client_timeout':2})
            self.assertEqual(result['summary']['incomplete_pairs'],2)
            self.assertEqual(len(set(seen)),4)
            self.assertNotIn(None,seen)
            for row in rows:
                diagnostic = row['diagnostic']
                self.assertIn(diagnostic['probe_id'],seen)
                if row['outcome']=='client_timeout':
                    self.assertNotIn('request_id',diagnostic)
                    self.assertEqual(diagnostic['events'][-1]['exception_type'],'ConnectTimeout')
            checkpoint = [json.loads(line) for line in progress.read_text().splitlines()]
            self.assertEqual(len(checkpoint),6)
            self.assertEqual(checkpoint[0]['scenario'],'promotion')
            self.assertEqual(checkpoint[-1]['summary'],result['summary'])
            signature = lambda row: (row['diagnostic']['probe_id'],row['outcome'])
            self.assertEqual(Counter(map(signature,rows)),Counter(signature(row) for row in checkpoint[1:-1]))
            self.assertNotIn('PRIVATE-',json.dumps(result)+progress.read_text())

    async def test_run_enables_promotion_checkpoint_without_changing_timeout(self):
        with patch.dict('os.environ',{'LOCAL_GATEWAY_TOKEN':'synthetic-only'}):
            for scenario in ('promotion','isolated','replacement'):
                captured = AsyncMock(return_value={})
                with patch('rehearsal.rollout_probe.capture',captured):
                    await run('127.0.0.1',Path('phase.json'),Path('ready'),scenario,1)
                self.assertEqual(captured.call_args.kwargs['checkpoint_file'],
                                 Path('phase.progress.jsonl') if scenario!='replacement' else None)
                self.assertEqual(captured.call_args.args[0].timeout.read,1.0)

    async def test_cancelled_promotion_keeps_completed_request_diagnostics(self):
        with tempfile.TemporaryDirectory() as folder:
            phase, ready, progress = [Path(folder)/name for name in ('phase.json','ready','progress.jsonl')]
            phase.write_text(json.dumps({'stable':time.monotonic()}))
            waiting = asyncio.Event()
            calls = 0

            async def sampled(client, probe):
                nonlocal calls
                calls += 1
                if calls>1:
                    waiting.set()
                    await asyncio.Event().wait()
                return (probe[0],'completed',.01,.02,True),{'probe_id':'a'*32,'events':[]}

            with patch('rehearsal.rollout_probe.sample_correlated_probe',side_effect=sampled):
                task = asyncio.create_task(capture(None,phase_file=phase,ready_file=ready,
                                                   scenario='promotion',checkpoint_file=progress))
                try:
                    await asyncio.wait_for(waiting.wait(),.2)
                finally:
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
            rows = [json.loads(line) for line in progress.read_text().splitlines()]
            self.assertEqual([row['type'] for row in rows],['start','request'])
            self.assertEqual(rows[-1]['diagnostic']['probe_id'],'a'*32)


if __name__=='__main__':
    unittest.main()
