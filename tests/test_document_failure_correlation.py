"""Keep verified gateway correlation without accepting a failed document response."""

import asyncio
import json
from unittest.mock import patch
from pathlib import Path
import sqlite3
import tempfile
import unittest
from uuid import uuid4

import httpx

from rehearsal.document_journey_demo import APP_HEADERS, REVIEW_HEADERS, fixture


class WaitingBody(httpx.AsyncByteStream):
    def __init__(self,started):self.started=started;self.closed=False
    async def __aiter__(self):
        self.started.set()
        yield b'PRIVATE-PARTIAL'
        await asyncio.Event().wait()
    async def aclose(self):self.closed=True


class FailureCorrelationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.harness=await fixture(Path(self.temp.name)/'run');self.addAsyncCleanup(self.harness.close)
        self.original=self.harness.gateway_client
        self.mode='envelope';self.observed={};self.started=asyncio.Event();self.waiting=None

        async def handler(request):
            language=json.loads(request.content)['response_language']
            response=await self.original.send(request);await response.aread()
            headers={k:v for k,v in response.headers.items() if k!='content-length'}
            self.observed[language]=response.headers['x-request-id']
            if self.mode=='headers':headers['x-model-revision']='unrelated'
            if self.mode=='wait':
                self.waiting=WaitingBody(self.started)
                return httpx.Response(200,headers=headers,stream=self.waiting)
            if self.mode=='json':return httpx.Response(200,headers=headers,content=b'PRIVATE-invalid JSON')
            if self.mode=='oversized':return httpx.Response(200,headers=headers,content=b'X'*65537)
            body=response.json();body['choices'][0]['finish_reason']='length'
            return httpx.Response(200,headers=headers,json=body)

        self.gateway=httpx.AsyncClient(transport=httpx.MockTransport(handler),
            base_url='http://synthetic-gateway.invalid',headers=dict(self.original.headers))
        self.addAsyncCleanup(self.gateway.aclose);self.harness.journey.gateway=self.gateway
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.harness.application),
            base_url='http://synthetic-app.invalid',headers=APP_HEADERS)
        self.addAsyncCleanup(self.client.aclose)

    async def submit(self,language='en',nonce=None):
        self.nonce=nonce or uuid4().hex
        return await self.client.post('/documents/synthetic-'+language+'/requests',
            json=dict(application_request_id=self.nonce,response_language=language))

    def assert_correlated(self,row,language='en',state='failed'):
        self.assertEqual(row['state'],state)
        self.assertEqual(row.get('gateway_request_id'),self.observed[language])
        self.assertEqual(row['model_revision'],'local-stable')
        self.assertEqual(row['gateway_receipt'],'completed')
        self.assertNotIn('proposal',row);self.assertNotIn('output',row)
        self.assertNotIn('PRIVATE',json.dumps(row))

    async def test_invalid_envelope_preserves_verified_receipt_in_both_languages(self):
        for language in ('en','ar'):
            row=(await self.submit(language)).json();self.assert_correlated(row,language)
            self.assertEqual(row['failure_category'],'gateway_body_mismatch')

    async def test_invalid_json_preserves_verified_receipt(self):
        self.mode='json';self.assert_correlated((await self.submit()).json())

    async def test_oversized_body_preserves_verified_receipt(self):
        self.mode='oversized';row=(await self.submit()).json();self.assert_correlated(row)
        self.assertEqual(row['failure_category'],'gateway_body_too_large')

    async def test_outer_timeout_preserves_receipt_without_partial_output(self):
        self.mode='wait';self.harness.journey.timeout=1
        row=(await self.submit()).json();self.assert_correlated(row)
        self.assertEqual(row['failure_category'],'gateway_timeout')
        self.assertTrue(self.waiting.closed)

    async def test_cancelled_body_preserves_receipt_and_reraises(self):
        self.mode='wait';nonce=uuid4().hex
        task=asyncio.create_task(self.submit(nonce=nonce))
        try:await asyncio.wait_for(self.started.wait(),3)
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):await task
        self.assert_correlated(self.harness.journey.store.get(nonce),state='cancelled')
        self.assertTrue(self.waiting.closed)

    async def test_missing_mismatched_or_unvalidated_receipt_is_not_attached(self):
        original=self.harness.journey.receipt_lookup
        for value in (None,{'request_id':'a'*32,'revision':'local-stable','outcome':'backend_failure','workload':'document-journey'}):
            async def lookup(_nonce):return value
            self.harness.journey.receipt_lookup=lookup
            row=(await self.submit()).json()
            self.assertEqual(row['failure_category'],'gateway_receipt_mismatch')
            self.assertNotIn('gateway_request_id',row)
            self.assertNotIn('gateway_receipt',row)
        self.harness.journey.receipt_lookup=original;self.mode='headers'
        row=(await self.submit()).json()
        self.assertEqual(row['failure_category'],'gateway_correlation_mismatch')
        self.assertNotIn('gateway_request_id',row)

    async def test_failed_retry_preserves_correlation_without_resubmit_or_review(self):
        nonce=uuid4().hex
        row=(await self.submit(nonce=nonce)).json();self.assert_correlated(row)
        calls=self.harness.backend.calls
        self.assertEqual((await self.submit(nonce=nonce)).json(),row)
        self.assertEqual(self.harness.backend.calls,calls)
        reviewed=await self.client.post('/requests/'+nonce+'/review',headers=REVIEW_HEADERS,
            json=dict(version=row['version'],decision='accept',note='Synthetic review.'))
        self.assertEqual(reviewed.status_code,409)

    async def test_concurrent_failures_keep_distinct_request_correlation(self):
        rows=await asyncio.gather(self.submit('en',uuid4().hex),self.submit('ar',uuid4().hex))
        for language,response in zip(('en','ar'),rows):self.assert_correlated(response.json(),language)
        self.assertNotEqual(rows[0].json()['gateway_request_id'],rows[1].json()['gateway_request_id'])

    async def test_timeout_during_receipt_lookup_does_not_claim_verified_context(self):
        entered=asyncio.Event()
        async def stalled(_nonce):
            entered.set()
            await asyncio.Event().wait()
        self.harness.journey.receipt_lookup=stalled;self.harness.journey.timeout=1
        row=(await self.submit()).json()
        self.assertTrue(entered.is_set())
        self.assertEqual(row['state'],'failed')
        self.assertEqual(row['failure_category'],'gateway_timeout')
        self.assertNotIn('gateway_request_id',row)

    async def test_failed_finalization_keeps_pending_and_does_not_resubmit(self):
        nonce=uuid4().hex
        with patch.object(self.harness.journey.store,'finish',side_effect=sqlite3.OperationalError('PRIVATE')):
            response=await self.submit(nonce=nonce)
        self.assertEqual(response.status_code,503)
        self.assertNotIn('PRIVATE',response.text)
        self.assertEqual(self.harness.journey.store.get(nonce)['state'],'pending')
        calls=self.harness.backend.calls
        self.assertEqual((await self.submit(nonce=nonce)).status_code,409)
        self.assertEqual(self.harness.backend.calls,calls)


if __name__=='__main__':unittest.main()
