"""Opt-in disposable-fixture tracing; never record payloads, URLs or credentials."""

import contextvars
import json
import math
import os
import re
import sys
import time
from uuid import uuid4
from rehearsal.evidence_json import strict_loads


PREFIX = 'REHEARSAL_TRACE '
HEADER = 'x-rehearsal-probe-id'
HEX = re.compile(r'[0-9a-f]{32}')
CURRENT = contextvars.ContextVar('rehearsal_trace', default=None)
HTTP_EVENTS = {f'{stage}.{suffix}' for stage in (
    'connection.connect_tcp', 'connection.start_tls', 'http11.send_request_headers',
    'http11.send_request_body', 'http11.receive_response_headers',
    'http11.receive_response_body', 'http11.response_closed',
) for suffix in ('started','complete','failed')}
EVENTS = HTTP_EVENTS | {'request.received','response.headers','response.first_body','response.finished','trace.limit_reached',
    'request.cancelled','request.failed','gateway.observation','caller.first_delta','caller.network_error','caller.failure'}
COMPONENTS = {'caller','gateway','upstream','gateway_httpx'}
ERROR_TYPES = {'CancelledError','GeneratorExit','StopAsyncIteration','ExceptionGroup','ValueError','KeyError','TypeError','RuntimeError','TimeoutError',
    'AssertionError','HTTPException','ClientDisconnect','ReadTimeout','WriteTimeout','ConnectTimeout','PoolTimeout',
    'ReadError','WriteError','ConnectError','CloseError','RemoteProtocolError','LocalProtocolError','ProtocolError',
    'NetworkError','DecodingError','UnsupportedProtocol','ProxyError','HTTPStatusError','OSError'}
OUTCOMES = {'completed','backend_failure','generation_timeout','cancelled','capacity_exceeded',
    'tokenization_capacity_exceeded','context_length_exceeded','workload_capacity_exceeded',
    'workload_rate_exceeded','tokenizer_unavailable','release_unavailable'}
_printed = 0


def safe_fields(values):
    result = {}
    for key, value in values.items():
        if key == 'request_id' and isinstance(value, str) and HEX.fullmatch(value):
            result[key] = value
        elif key == 'model_revision' and value in ('local-stable','local-candidate'):
            result[key] = value
        elif key == 'status' and type(value) is int and 100 <= value <= 599:
            result[key] = value
        elif key in ('duration_ms','first_delta_ms') and type(value) in (int,float) and math.isfinite(value) and value >= 0:
            result[key] = round(value, 4)
        elif key == 'exception_type' and isinstance(value, str) and value in ERROR_TYPES:
            result[key] = value
        elif key == 'outcome' and isinstance(value, str) and value in OUTCOMES:
            result[key] = value
    return result


def emit_stdout(row):
    global _printed
    if _printed < 20000:
        _printed += 1
        try:
            print(PREFIX + json.dumps(row, separators=(',',':')), flush=True)
        except OSError:
            pass  # Diagnostic output must not change request behavior.
    elif _printed == 20000:
        _printed += 1
        try:
            print(PREFIX + json.dumps({**row, 'event':'trace.limit_reached'}), flush=True)
        except OSError:
            pass


class Trace:
    def __init__(self, probe_id, component, sink=None):
        if not isinstance(probe_id, str) or not HEX.fullmatch(probe_id) or component not in COMPONENTS:
            raise ValueError('Invalid synthetic trace identity.')
        self.probe_id, self.component, self.sink = probe_id, component, sink or emit_stdout
        self.started = time.monotonic()
        self.count = self.dropped = 0

    def emit(self, event, **values):
        if event not in EVENTS:
            return
        if self.count >= 64:
            self.dropped += 1
            return
        self.count += 1
        now = time.monotonic()
        self.sink({'probe_id':self.probe_id, 'component':self.component, 'event':event,
                   'monotonic_seconds':round(now, 6), 'elapsed_ms':round((now-self.started)*1000, 4),
                   **safe_fields(values)})

    async def http_event(self, name, info):
        error = info.get('exception')
        self.emit(name, exception_type=type(error).__name__ if error is not None else None)


class CorrelationMiddleware:
    def __init__(self, app, component='gateway'):
        self.app, self.component = app, component

    async def __call__(self, scope, receive, send):
        headers = [v for k,v in scope.get('headers', []) if k.lower() == HEADER.encode()]
        probe_id = headers[0].decode('ascii', errors='replace') if len(headers) == 1 else ''
        if scope['type'] != 'http' or scope.get('path') != '/v1/chat/completions' or not HEX.fullmatch(probe_id):
            return await self.app(scope, receive, send)
        trace = Trace(probe_id, self.component)
        context = CURRENT.set(trace)
        trace.emit('request.received')
        first = True
        async def traced_send(message):
            nonlocal first
            if message['type'] == 'http.response.start':
                observed = {k.decode(errors='replace').lower():v.decode(errors='replace') for k,v in message.get('headers', [])}
                trace.emit('response.headers', status=message['status'], request_id=observed.get('x-request-id'),
                           model_revision=observed.get('x-model-revision'))
            elif message['type'] == 'http.response.body':
                if first and message.get('body'):
                    first = False
                    trace.emit('response.first_body')
                if not message.get('more_body', False):
                    trace.emit('response.finished')
            await send(message)
        try:
            await self.app(scope, receive, traced_send)
        except BaseException as error:
            trace.emit('request.cancelled' if type(error).__name__ == 'CancelledError' else 'request.failed',
                       exception_type=type(error).__name__)
            raise
        finally:
            CURRENT.reset(context)


def instrument_upstream(client):
    trace = CURRENT.get()
    if trace is None:
        return
    upstream = Trace(trace.probe_id, 'gateway_httpx')
    async def request_hook(request):
        request.headers[HEADER] = trace.probe_id
        request.extensions['trace'] = upstream.http_event
    client.event_hooks['request'].append(request_hook)


def instrument_probe_requests(client, records):
    """Attach bounded diagnostics to owned evaluator calls, after its auth check."""
    async def request_hook(request):
        events = []
        trace = Trace(uuid4().hex, 'caller', sink=events.append)
        row = {'probe_id':trace.probe_id, 'events':events}
        records.append(row)
        request.headers[HEADER] = trace.probe_id
        request.extensions['trace'] = trace.http_event
        request.extensions['_rehearsal_probe'] = (trace,row)
    async def response_hook(response):
        trace, row = response.request.extensions['_rehearsal_probe']
        observed = safe_fields({'status':response.status_code, 'request_id':response.headers.get('x-request-id'),
                               'model_revision':response.headers.get('x-model-revision')})
        row.update(observed)
        trace.emit('response.headers', **observed)
    client.event_hooks['request'].append(request_hook)
    client.event_hooks['response'].append(response_hook)


def create_app():
    if os.environ.get('REHEARSAL_CORRELATION') != '1' or os.environ.get('VLLM_ORIGIN') != 'http://127.0.0.1:8001':
        raise ValueError('Correlation gateway is restricted to the explicit loopback protocol fixture.')
    from platform_local.gateway import create_app as gateway
    from platform_local.vllm_backend import VllmBackend
    backend = VllmBackend(os.environ['VLLM_ORIGIN'], os.environ['VLLM_MODEL'], os.environ.get('VLLM_UPSTREAM_TOKEN'))
    backend.instrument_client = instrument_upstream
    async def observe(observation):
        if trace := CURRENT.get():
            trace.emit('gateway.observation', request_id=observation.request_id, outcome=observation.outcome,
                       duration_ms=observation.duration_ms, first_delta_ms=observation.first_delta_ms)
    return CorrelationMiddleware(gateway(backend=backend, readiness_check=backend.ready, release_token='',
        timeout_seconds=float(os.environ.get('GATEWAY_TIMEOUT_SECONDS','20')),
        max_concurrent=int(os.environ.get('GATEWAY_MAX_CONCURRENT','2')), observe=observe))


def filter_records(lines):
    records, rejected = [], 0
    for line in lines:
        if not line.startswith(PREFIX):
            continue
        if len(line) > 4096 or len(records) >= 10000:
            rejected += 1
            continue
        try:
            row = strict_loads(line[len(PREFIX):])
            if (row.get('event') not in EVENTS
                or row.get('component') not in COMPONENTS or not HEX.fullmatch(row.get('probe_id',''))
                or any(type(row.get(key)) not in (int,float) or not math.isfinite(row[key]) or row[key] < 0
                       for key in ('monotonic_seconds','elapsed_ms'))):
                raise ValueError('Invalid diagnostic row.')
            records.append({key:row[key] for key in ('probe_id','component','event','monotonic_seconds','elapsed_ms')}
                           | safe_fields(row))
        except (ValueError, TypeError, AttributeError, OverflowError):
            rejected += 1
    return {'schema_version':1, 'records':records, 'rejected_or_overflow_rows':rejected,
            'scope':'Filtered synthetic fixture events only; missing records do not prove non-receipt.'}


if __name__ == '__main__':
    print(json.dumps(filter_records(sys.stdin), indent=2))
