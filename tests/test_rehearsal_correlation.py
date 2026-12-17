"""Synthetic correlation tests with no real cluster, model or private endpoint."""

import asyncio
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import httpx

from platform_local.gateway import create_app as gateway
from platform_local.vllm_backend import VllmBackend
from rehearsal.rollout_probe import capture, sample_correlated_probe
from rehearsal.evaluate import DATASETS, evaluate, load_dataset
from rehearsal.release_gate import assess
from rehearsal.trace_gateway import (
    CURRENT, HEADER, PREFIX, CorrelationMiddleware, Trace, create_app, filter_records, instrument_upstream,
    instrument_probe_requests,
)


PROBE = ('en','PRIVATE-PROMPT','expected')
REQUEST_ID = 'a'*32
FRAMES = b'data: {"type":"delta","delta":"expected"}\n\ndata: {"type":"completed"}\n\n'
HEADERS = {'content-type':'text/event-stream','x-request-id':REQUEST_ID,'x-model-revision':'local-stable',
           'authorization':'PRIVATE-CREDENTIAL'}


class PartialStream(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b'data: {"type":"delta","delta":"expected"}\n\n'
        raise httpx.ReadTimeout('PRIVATE-EXCEPTION')


class ProbeCorrelationTests(unittest.IsolatedAsyncioTestCase):
    async def test_evaluator_hooks_keep_case_inventory_and_gate_decisions(self):
        path = DATASETS['bilingual-v1']
        cases = {row['prompt']:row for row in load_dataset(path)[2]}
        for failed in (False,True):
            diagnostics = []
            def handler(request):
                if 'authorization' not in request.headers:
                    return httpx.Response(401)
                case = cases[json.loads(request.content)['messages'][0]['content']]
                if failed and case['id'] == next(iter(cases.values()))['id']:
                    raise httpx.ReadTimeout('PRIVATE-EXCEPTION')
                self.assertEqual(request.headers[HEADER], diagnostics[-1]['probe_id'])
                body = 'data: '+json.dumps({'type':'delta','delta':case['expected']})+'\n\n'
                body += 'data: {"type":"completed"}\n\n'
                return httpx.Response(200, headers=HEADERS, text=body)
            async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.MockTransport(handler)) as client:
                self.assertEqual((await client.post('/v1/chat/completions', json={})).status_code, 401)
                client.headers['authorization'] = 'Bearer fixture'
                instrument_probe_requests(client, diagnostics)
                report = await evaluate(client,label='fixture',revision='a'*40,environment='protocol-fixture',dataset_path=path)
            self.assertEqual(len(diagnostics),len(report['cases']))
            for case, diagnostic in zip(report['cases'],diagnostics):
                case['diagnostic'] = diagnostic
            gate = assess(report,dataset_path=path,revision='a'*40,environment='protocol-fixture',max_output_tokens=16,
                          minima={'en':'1','ar':'1'})
            self.assertEqual(gate['decision'], 'block' if failed else 'allow')
            self.assertNotIn('PRIVATE-',json.dumps(diagnostics))

    async def test_checkpoint_retains_completed_request_if_capture_is_cancelled(self):
        with tempfile.TemporaryDirectory() as folder:
            phase, ready, progress = (Path(folder)/name for name in ('phase.json','ready','progress.jsonl'))
            phase.write_text(json.dumps({'stable':time.monotonic()}))
            waiting = asyncio.Event()
            calls = 0
            async def sampled(client, probe):
                nonlocal calls
                calls += 1
                if calls > 1:
                    waiting.set()
                    await asyncio.Event().wait()
                return (probe[0],'completed',.01,.02,True), {'probe_id':'a'*32,'events':[]}
            with patch('rehearsal.rollout_probe.sample_correlated_probe',side_effect=sampled):
                task = asyncio.create_task(capture(None,phase_file=phase,ready_file=ready,scenario='isolated',checkpoint_file=progress))
                try:
                    await asyncio.wait_for(waiting.wait(),3)
                finally:
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
            rows = [json.loads(line) for line in progress.read_text().splitlines()]
            self.assertEqual([row['type'] for row in rows],['start','request'])
            self.assertEqual(rows[-1]['outcome'],'completed')
            self.assertNotIn('summary',rows[-1])

    async def test_success_retains_ids_and_timing_without_payloads(self):
        seen = []
        def handler(request):
            seen.append(request.headers[HEADER])
            self.assertIn('trace', request.extensions)
            return httpx.Response(200, headers=HEADERS, content=FRAMES)
        async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.MockTransport(handler)) as client:
            result, diagnostic = await sample_correlated_probe(client, PROBE)
        self.assertEqual(result[1], 'completed')
        self.assertEqual(seen, [diagnostic['probe_id']])
        self.assertEqual(diagnostic['request_id'], REQUEST_ID)
        self.assertEqual(diagnostic['status'], 200)
        self.assertIn('caller.first_delta', [row['event'] for row in diagnostic['events']])
        self.assertNotIn('PRIVATE-', json.dumps(diagnostic))

    async def test_partial_timeout_preserves_observations_without_retry(self):
        attempts = []
        def handler(request):
            attempts.append(request)
            return httpx.Response(200, headers=HEADERS, stream=PartialStream())
        async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.MockTransport(handler)) as client:
            result, diagnostic = await sample_correlated_probe(client, PROBE)
        self.assertEqual(result[1], 'client_timeout')
        self.assertEqual(len(attempts), 1)
        self.assertEqual(diagnostic['request_id'], REQUEST_ID)
        self.assertIn('caller.first_delta', [row['event'] for row in diagnostic['events']])
        self.assertEqual(diagnostic['events'][-1]['exception_type'], 'ReadTimeout')
        self.assertNotIn('PRIVATE-', json.dumps(diagnostic))

    async def test_before_headers_timeout_has_no_invented_gateway_id(self):
        def handler(request):
            raise httpx.ReadTimeout('PRIVATE-EXCEPTION')
        async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.MockTransport(handler)) as client:
            result, diagnostic = await sample_correlated_probe(client, PROBE)
        self.assertEqual(result[1], 'client_timeout')
        self.assertNotIn('request_id', diagnostic)
        self.assertNotIn('status', diagnostic)
        self.assertEqual(diagnostic['events'][-1]['exception_type'], 'ReadTimeout')


class ServerCorrelationTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_owned_http_upstream_trace_joins_caller_gateway_and_transport(self):
        records, received = [], []
        async def respond(reader, writer):
            try:
                head = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 3)
                headers = dict(line.split(b':',1) for line in head.split(b'\r\n')[1:] if b':' in line)
                headers = {key.lower():value.strip() for key,value in headers.items()}
                await reader.readexactly(int(headers[b'content-length']))
                received.append(headers[HEADER.encode()].decode())
                body = (b'data: {"choices":[{"index":0,"delta":{"content":"expected"},"finish_reason":null}]}\n\n'
                        b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}\n\n'
                        b'data: [DONE]\n\n')
                writer.write(b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\nContent-Length: '
                             + str(len(body)).encode() + b'\r\n\r\n' + body)
                await writer.drain()
            finally:
                writer.close()
                await writer.wait_closed()
        server = await asyncio.start_server(respond, '127.0.0.1', 0)
        async with server:
            port = server.sockets[0].getsockname()[1]
            owned_backend = VllmBackend(f'http://127.0.0.1:{port}', 'fixture')
            env = {'REHEARSAL_CORRELATION':'1','VLLM_ORIGIN':'http://127.0.0.1:8001',
                   'VLLM_MODEL':'fixture','LOCAL_GATEWAY_TOKEN':'fixture-only-token'}
            # Windows OpenSSL first-use initialization needs this OS location.
            # Keep other inherited settings cleared, including real credentials.
            if os.name == 'nt' and 'SystemRoot' in os.environ:
                env['SystemRoot'] = os.environ['SystemRoot']
            with patch.dict(os.environ, env, clear=True), \
                 patch('platform_local.vllm_backend.VllmBackend', return_value=owned_backend), \
                 patch('rehearsal.trace_gateway.emit_stdout', side_effect=records.append):
                app = create_app()
                async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.ASGITransport(app=app),
                    headers={'authorization':'Bearer fixture-only-token'}) as client:
                    result, diagnostic = await sample_correlated_probe(client, PROBE)
        self.assertEqual(result[1], 'completed')
        self.assertEqual(received, [diagnostic['probe_id']])
        self.assertEqual({row['probe_id'] for row in records}, {diagnostic['probe_id']})
        self.assertIn('connection.connect_tcp.complete', [row['event'] for row in records])
        observed, = [row for row in records if row['event'] == 'gateway.observation']
        self.assertEqual(observed['request_id'], diagnostic['request_id'])
        self.assertEqual(observed['outcome'], 'completed')
        self.assertNotIn('PRIVATE-', json.dumps(records))

    async def test_asgi_context_headers_and_bodies_are_sanitised(self):
        async def backend(request):
            yield 'PRIVATE-COMPLETION'
        records = []
        app = CorrelationMiddleware(gateway('fixture-only-token', backend, release_token=''))
        async with httpx.AsyncClient(base_url='http://fixture', transport=httpx.ASGITransport(app=app)) as client:
            with patch('rehearsal.trace_gateway.emit_stdout', side_effect=records.append):
                result = await client.post('/v1/chat/completions',
                    headers={'Authorization':'Bearer fixture-only-token', HEADER:'b'*32},
                    json={'model':'local-test','stream':True,'messages':[{'role':'user','content':'PRIVATE-PROMPT'}]})
                result.raise_for_status()
        self.assertEqual(records[0]['event'], 'request.received')
        self.assertEqual(records[-1]['event'], 'response.finished')
        response, = [row for row in records if row['event'] == 'response.headers']
        self.assertEqual(response['request_id'], result.headers['x-request-id'])
        self.assertNotIn('PRIVATE-', json.dumps(records))
        self.assertIsNone(CURRENT.get())

    async def test_upstream_hook_correlates_and_drops_trace_info_secrets(self):
        records = []
        trace = Trace('b'*32, 'gateway', sink=records.append)
        async def handler(request):
            self.assertEqual(request.headers[HEADER], trace.probe_id)
            await request.extensions['trace']('http11.receive_response_headers.failed',
                {'exception':httpx.ReadTimeout('PRIVATE-EXCEPTION'),'headers':{'authorization':'PRIVATE-CREDENTIAL'}})
            return httpx.Response(200)
        token = CURRENT.set(trace)
        try:
            with patch('rehearsal.trace_gateway.emit_stdout', side_effect=records.append):
                async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                    instrument_upstream(client)
                    await client.get('http://fixture/PRIVATE-URL')
        finally:
            CURRENT.reset(token)
        self.assertEqual(records[0]['component'], 'gateway_httpx')
        self.assertEqual(records[0]['exception_type'], 'ReadTimeout')
        self.assertNotIn('PRIVATE-', json.dumps(records))


class TraceSafetyTests(unittest.TestCase):
    def test_trace_and_log_filter_are_bounded_and_allowlisted(self):
        records = []
        trace = Trace('c'*32,'caller',sink=records.append)
        for _ in range(70):
            trace.emit('caller.failure', exception_type='ReadTimeout', prompt='PRIVATE-PROMPT')
        self.assertEqual((len(records), trace.dropped), (64,6))
        lines = ['untrusted raw log PRIVATE-CREDENTIAL', PREFIX+'invalid', PREFIX+('x'*5000)]
        lines += [PREFIX+json.dumps(records[0] | {'raw_payload':'PRIVATE-PAYLOAD','outcome':'PRIVATE_CREDENTIAL'})]
        lines += [PREFIX+json.dumps(records[0] | {'elapsed_ms':10**400})]
        report = filter_records(lines)
        self.assertEqual(len(report['records']), 1)
        self.assertEqual(report['rejected_or_overflow_rows'], 3)
        self.assertNotIn('PRIVATE-', json.dumps(report))

    def test_fixture_factory_refuses_unflagged_or_external_configuration(self):
        for env in ({}, {'REHEARSAL_CORRELATION':'1','VLLM_ORIGIN':'https://private.invalid'}):
            with patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError):
                create_app()
