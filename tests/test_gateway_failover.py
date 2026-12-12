import json
import unittest
from unittest.mock import patch

import httpx

from platform_local.benchmark import FIXTURES
from rehearsal.gateway_failover import (
    CheckFailed,fixture_environment,interrupted_tail,observe_probe,postgres_fixture_dsn,summarize,
)


class GatewayFaultTests(unittest.IsolatedAsyncioTestCase):
    async def test_probe_captures_revision_and_request_id_without_replaying(self):
        calls=[]
        def handler(request):
            calls.append(request)
            body=''.join('data: '+json.dumps(event)+'\n\n' for event in
                         [{'type':'delta','delta':'approved'},{'type':'completed'}])
            return httpx.Response(200,headers={'Content-Type':'text/event-stream',
                'X-Model-Revision':'candidate','X-Request-ID':'synthetic-id'},text=body)
        async with httpx.AsyncClient(base_url='http://fixture',transport=httpx.MockTransport(handler)) as client:
            good=await observe_probe(client,FIXTURES[0],phase='test',gateway='standby',expected_revision='candidate')
            wrong=await observe_probe(client,FIXTURES[0],phase='test',gateway='standby',expected_revision='stable')
        self.assertEqual(len(calls),2)
        self.assertTrue(good['exact'] and good['revision_correct'])
        self.assertEqual(good['request_id'],'synthetic-id')
        self.assertTrue(wrong['exact'])
        self.assertFalse(wrong['revision_correct'])

    async def test_failed_probe_is_one_attempt_and_is_not_counted_as_success(self):
        calls=[]
        def handler(request):
            calls.append(request)
            raise httpx.ConnectError('synthetic closed listener',request=request)
        async with httpx.AsyncClient(base_url='http://fixture',transport=httpx.MockTransport(handler)) as client:
            failed=await observe_probe(client,FIXTURES[0],phase='detection',gateway='primary',expected_revision='candidate')
        self.assertEqual(len(calls),1)
        self.assertEqual(failed['outcome'],'transport_or_protocol_error')
        summary=summarize([failed])
        self.assertEqual((summary['attempted'],summary['completed'],summary['exact']),(1,0,0))
        self.assertIsNone(summary['completion_ms']['p95'])

    async def test_partial_stream_requires_missing_completion_not_just_an_exception(self):
        async def interrupted(completed=False):
            if completed:yield json.dumps({'type':'completed'})
            raise httpx.RemoteProtocolError('synthetic interrupted transport')
        partial=await interrupted_tail(interrupted())
        completed=await interrupted_tail(interrupted(True))
        self.assertEqual(partial['outcome'],'transport_interruption')
        self.assertFalse(partial['completion_observed'])
        self.assertTrue(completed['completion_observed'])
        self.assertFalse(partial['replayed'])
        async def empty():
            if False:yield ''
        self.assertEqual((await interrupted_tail(empty()))['outcome'],'incomplete_stream')
        async def timed_out():
            yield json.dumps({'type':'generation_timeout'})
        timeout=await interrupted_tail(timed_out())
        self.assertEqual(timeout['outcome'],'gateway_terminal_failure')
        self.assertEqual(timeout['observed_event_types'],['generation_timeout'])

    def test_owned_fixture_configuration_does_not_inherit_private_settings(self):
        with patch.dict('os.environ',{'PATH':'fixture','PLATFORM_POSTGRES_DSN':'private',
                    'PLATFORM_BROWSER_SSO':'private','LOCAL_GATEWAY_TOKEN':'private','PGPASSWORD':'private',
                    'GPUOPS_PRIVATE_SETTING':'private','OTEL_EXPORTER_OTLP_ENDPOINT':'private'},clear=True):
            value=fixture_environment({'LOCAL_GATEWAY_TOKEN':'owned-token','PLATFORM_POSTGRES_DSN':''})
        self.assertEqual(value,{'PATH':'fixture','LOCAL_GATEWAY_TOKEN':'owned-token','PLATFORM_POSTGRES_DSN':''})
        with patch.dict('os.environ',{},clear=True),self.assertRaises(CheckFailed):postgres_fixture_dsn()
