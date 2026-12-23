"""Synthetic gateway receipts do not excuse malformed application completions."""

from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

import httpx

from rehearsal.document_journey_demo import APP_HEADERS, REVIEW_HEADERS, fixture


class CompletionEnvelopeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.harness=await fixture(Path(self.temp.name)/'run')
        self.addAsyncCleanup(self.harness.close)
        self.original=self.harness.gateway_client
        self.mutate=lambda body:None

        async def handler(request):
            response=await self.original.send(request)
            await response.aread()
            body=response.json()
            self.mutate(body)
            headers={k:v for k,v in response.headers.items() if k!='content-length'}
            return httpx.Response(response.status_code,headers=headers,json=body)

        self.gateway=httpx.AsyncClient(transport=httpx.MockTransport(handler),
            base_url='http://synthetic-gateway.invalid',headers=dict(self.original.headers))
        self.addAsyncCleanup(self.gateway.aclose)
        self.harness.journey.gateway=self.gateway
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.harness.application),
                                     base_url='http://synthetic-app.invalid',headers=APP_HEADERS)
        self.addAsyncCleanup(self.client.aclose)

    async def assert_refused(self,mutate):
        self.mutate=mutate
        for language in ('en','ar'):
            nonce=uuid4().hex
            response=await self.client.post('/documents/synthetic-'+language+'/requests',
                json=dict(application_request_id=nonce,response_language=language))
            row=response.json()
            self.assertEqual(row['state'],'failed')
            self.assertNotIn('proposal',row)
            self.assertNotIn('output',row)
            self.assertNotIn('PRIVATE',response.text)
            calls=self.harness.backend.calls
            retry=await self.client.post('/documents/synthetic-'+language+'/requests',
                json=dict(application_request_id=nonce,response_language=language))
            self.assertEqual(retry.json(),row)
            self.assertEqual(self.harness.backend.calls,calls)
            reviewed=await self.client.post('/requests/'+nonce+'/review',headers=REVIEW_HEADERS,
                json=dict(version=row['version'],decision='accept',note='Synthetic review.'))
            self.assertEqual(reviewed.status_code,409)

    async def test_length_finish_is_not_a_reviewable_proposal(self):
        await self.assert_refused(lambda body:body['choices'][0].update(finish_reason='length'))

    async def test_missing_finish_is_not_a_reviewable_proposal(self):
        await self.assert_refused(lambda body:body['choices'][0].pop('finish_reason'))
        await self.assert_refused(lambda body:body['choices'][0].update(finish_reason='content_filter'))

    async def test_nonassistant_message_is_not_a_reviewable_proposal(self):
        await self.assert_refused(lambda body:body['choices'][0]['message'].update(role='user'))

    async def test_wrong_object_and_index_are_not_reviewable(self):
        for mutate in (lambda body:body.update(object='chat.completion.chunk'),
                       lambda body:body['choices'][0].update(index=True),
                       lambda body:body['choices'][0].update(index=1)):
            await self.assert_refused(mutate)

    async def test_error_or_refusal_metadata_is_not_ignored(self):
        for mutate in (lambda body:body.update(error={'message':'PRIVATE-ERROR'}),
                       lambda body:body['choices'][0]['message'].update(refusal='PRIVATE-REFUSAL')):
            await self.assert_refused(mutate)

    async def test_tool_metadata_is_not_a_text_proposal(self):
        for field in ('tool_calls','function_call'):
            await self.assert_refused(lambda body:body['choices'][0]['message'].update({field:{'name':'PRIVATE-TOOL'}}))

    async def test_malformed_choices_and_message_shapes_fail_closed(self):
        for mutate in (lambda body:body.update(choices={}),
                       lambda body:body.update(choices=[None]),
                       lambda body:body['choices'][0].update(message=[]),
                       lambda body:body['choices'][0]['message'].pop('role')):
            await self.assert_refused(mutate)

    async def test_valid_stop_with_null_optional_metadata_preserves_bilingual_review(self):
        self.mutate=lambda body:body['choices'][0]['message'].update(refusal=None,tool_calls=None,function_call=None)
        for language in ('en','ar'):
            nonce=uuid4().hex
            response=await self.client.post('/documents/synthetic-'+language+'/requests',
                json=dict(application_request_id=nonce,response_language=language))
            row=response.json()
            self.assertEqual(row['state'],'awaiting_review')
            self.assertEqual(row['citation_status'],'verified')
            reviewed=await self.client.post('/requests/'+nonce+'/review',headers=REVIEW_HEADERS,
                json=dict(version=row['version'],decision='accept',note='Synthetic review.'))
            self.assertEqual(reviewed.json()['state'],'accepted')
            self.assertFalse(reviewed.json()['independent_acceptance'])


if __name__=='__main__':
    unittest.main()
