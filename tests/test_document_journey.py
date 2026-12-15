"""Synthetic workflow and transaction faults; no model or actual human acceptance."""

import asyncio
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx

from platform_local.document_journey import JourneyStore, Span
from rehearsal.document_journey_demo import APP_HEADERS, REVIEW_HEADERS, fixture


class JourneyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.harness=await fixture(self.root/'run')
        self.addAsyncCleanup(self.harness.close)
        self.journey=self.harness.journey
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.harness.application),base_url='http://synthetic',headers=APP_HEADERS)
        self.addAsyncCleanup(self.client.aclose)
        self.nonce=uuid4().hex

    async def submit(self,document='synthetic-en',**changes):
        return await self.client.post(f'/documents/{document}/requests',json=dict(
            application_request_id=self.nonce,response_language='ar' if document.endswith('ar') else 'en',**changes))

    async def review(self,version=1,decision='accept',**options):
        return await self.client.post(f'/requests/{self.nonce}/review',headers=options.pop('headers',REVIEW_HEADERS),
            json=dict(version=version,decision=decision,note='Synthetic role test.',**options))

    async def test_english_arabic_circuit_correlates_persisted_gateway_and_separate_review(self):
        for language in ('en','ar'):
            self.nonce=uuid4().hex
            response=await self.submit('synthetic-'+language)
            self.assertEqual(response.status_code,200)
            row=response.json();self.assertEqual(row['state'],'awaiting_review')
            self.assertEqual(row['response_language'],language)
            self.assertEqual(row['gateway_receipt'],'completed')
            receipt=self.harness.operations.request_receipt(row['gateway_request_id'])
            self.assertEqual(receipt['revision'],row['model_revision'])
            self.assertEqual(receipt['workload'],'document-journey')
            final=await self.review()
            self.assertEqual(final.status_code,200)
            self.assertEqual(final.json()['state'],'accepted')
            self.assertFalse(final.json()['independent_acceptance'])
            reopened=JourneyStore(self.journey.store.path).get(self.nonce)
            self.assertEqual(reopened['version'],2)
            self.assertEqual(reopened['reviewer'],'fixture-reviewer')
        self.assertEqual(self.harness.backend.calls,2)

    async def test_unauthorized_document_submit_and_read_disclose_no_source(self):
        denied=await self.client.post('/documents/synthetic-en/requests',headers={'Authorization':'bad'},
            json=dict(application_request_id=self.nonce,response_language='en'))
        self.assertEqual(denied.status_code,401)
        denied=await self.client.post('/documents/synthetic-en/requests',headers={'Authorization':'Bearer synthetic-other'},
            json=dict(application_request_id=self.nonce,response_language='en'))
        self.assertEqual(denied.status_code,404)
        self.assertEqual(self.harness.backend.calls,0)
        await self.submit()
        response=await self.client.get(f'/requests/{self.nonce}',headers={'Authorization':'Bearer synthetic-other'})
        self.assertEqual(response.status_code,404)
        self.assertNotIn('AED',response.text)

    async def test_source_permissions_and_actor_cannot_be_supplied_by_caller(self):
        for field in ('source','owner','readers','proposal','document_digest'):
            response=await self.submit(**{field:'forged'})
            self.assertEqual(response.status_code,400)
        self.assertEqual(self.harness.backend.calls,0)

    async def test_completed_retry_reuses_request_without_second_gateway_call(self):
        first=(await self.submit()).json();second=(await self.submit()).json()
        self.assertEqual(first,second)
        self.assertEqual(self.harness.backend.calls,1)

    async def test_request_id_cannot_be_rebound_to_other_document(self):
        await self.submit()
        response=await self.submit('synthetic-ar')
        self.assertEqual(response.status_code,409)
        self.assertEqual(self.harness.backend.calls,1)

    async def test_wrong_value_needs_correction_and_cannot_be_accepted(self):
        self.harness.backend.output=json.dumps(dict(value='AED 99',quote='Total: AED 20.'))
        response=await self.submit()
        self.assertEqual(response.json()['state'],'needs_correction')
        self.assertEqual((await self.review()).status_code,409)
        rejected=await self.review(decision='reject')
        self.assertEqual(rejected.json()['state'],'rejected')

    async def test_right_value_with_unapproved_quote_cannot_be_accepted(self):
        self.harness.backend.output=json.dumps(dict(value='AED 20',quote='AED 20'))
        self.assertEqual((await self.submit()).json()['citation_status'],'unverified')
        self.assertEqual((await self.review()).status_code,409)

    async def test_conflicting_canonical_facts_block_acceptance(self):
        doc=self.journey.documents['synthetic-en']
        changed=doc.model_copy(update=dict(source='Total: AED 20. Total: AED 99.',spans=(
            Span(value='AED 20',quote='Total: AED 20.'),Span(value='AED 99',quote='Total: AED 99.'))))
        self.journey.documents[doc.id]=changed
        self.harness.backend.output=json.dumps(dict(value='AED 20',quote='Total: AED 20.'))
        self.assertEqual((await self.submit()).json()['state'],'needs_correction')
        self.assertEqual((await self.review()).status_code,409)

    async def test_abstention_is_retained_and_requires_followup_not_acceptance(self):
        self.harness.backend.output='{"value":null,"quote":null}'
        self.assertEqual((await self.submit()).json()['state'],'abstained')
        self.assertEqual((await self.review()).status_code,409)

    async def test_malformed_or_extra_model_claims_fail_closed_and_are_not_echoed(self):
        for output in ('not JSON', '{"value":"AED 20","quote":"Total: AED 20.","private":"hidden"}',
                       '{"value":"AED 20","value":"AED 99","quote":"Total: AED 20."}'):
            self.nonce=uuid4().hex;self.harness.backend.output=output
            response=await self.submit()
            self.assertEqual(response.json()['state'],'failed')
            self.assertNotIn('hidden',response.text)
            self.assertNotIn('output',response.json())

    async def test_missing_or_wrong_persisted_receipt_blocks_success(self):
        for receipt in (None,dict(request_id='a'*32,revision='other',outcome='completed',workload='document-journey')):
            async def lookup(_nonce):return receipt
            self.journey.receipt_lookup=lookup;self.nonce=uuid4().hex
            response=await self.submit()
            self.assertEqual(response.json()['state'],'failed')
            self.assertEqual(response.json()['failure_category'],'gateway_receipt_mismatch')

    async def test_revision_mismatch_blocks_success(self):
        self.journey.revision='unrelated-revision'
        row=(await self.submit()).json()
        self.assertEqual(row['state'],'failed')
        self.assertEqual(row['failure_category'],'gateway_correlation_mismatch')

    async def test_requester_cannot_approve_own_result_even_with_review_role(self):
        doc=self.journey.documents['synthetic-en']
        self.journey.documents[doc.id]=doc.model_copy(update=dict(reviewers=doc.reviewers|{'fixture-reader'}))
        await self.submit()
        self.assertEqual((await self.review(headers=APP_HEADERS)).status_code,403)

    async def test_stale_review_cannot_overwrite_decision(self):
        await self.submit();self.assertEqual((await self.review()).status_code,200)
        self.assertEqual((await self.review(decision='reject')).status_code,409)
        self.assertEqual(JourneyStore(self.journey.store.path).get(self.nonce)['state'],'accepted')

    async def test_permission_revocation_blocks_read_and_review_after_submission(self):
        await self.submit();doc=self.journey.documents['synthetic-en']
        self.journey.documents[doc.id]=doc.model_copy(update=dict(readers=frozenset({'other'}),reviewers=frozenset({'other-reviewer'})))
        self.assertEqual((await self.client.get(f'/requests/{self.nonce}')).status_code,404)
        self.assertEqual((await self.review()).status_code,404)

    async def test_midflight_revocation_does_not_return_proposal_or_queue_acceptance(self):
        original=self.journey.generate
        async def generate(*args):
            result=await original(*args)
            doc=self.journey.documents['synthetic-en']
            self.journey.documents[doc.id]=doc.model_copy(update=dict(readers=frozenset({'other'})))
            return result
        self.journey.generate=generate
        response=await self.submit()
        self.assertEqual(response.status_code,404)
        self.assertNotIn('AED',response.text)
        row=self.journey.store.get(self.nonce)
        self.assertEqual(row['state'],'failed')
        self.assertNotIn('proposal',row)

    async def test_document_reader_cannot_read_another_requesters_result(self):
        doc=self.journey.documents['synthetic-en']
        self.journey.documents[doc.id]=doc.model_copy(update=dict(readers=doc.readers|{'fixture-other'}))
        await self.submit()
        response=await self.client.get(f'/requests/{self.nonce}',headers={'Authorization':'Bearer synthetic-other'})
        self.assertEqual(response.status_code,404)

    async def test_timeout_is_recorded_and_retry_does_not_resubmit(self):
        async def generate(*_args):await asyncio.Event().wait()
        self.journey.generate=generate;self.journey.timeout=.1
        response=await self.submit()
        self.assertEqual(response.json()['failure_category'],'gateway_timeout')
        self.assertEqual(response.json()['state'],'failed')
        self.assertEqual((await self.submit()).json()['state'],'failed')

    async def test_changed_document_or_contract_cannot_use_old_review(self):
        await self.submit();doc=self.journey.documents['synthetic-en']
        self.journey.documents[doc.id]=doc.model_copy(update=dict(version='v2'))
        self.assertEqual((await self.review()).status_code,409)
        self.journey.documents[doc.id]=doc
        with patch('platform_local.document_journey.CONTRACT_DIGEST','f'*64):
            self.assertEqual((await self.review()).status_code,409)
        with patch('platform_local.document_journey.JOURNEY_DIGEST','f'*64):
            self.assertEqual((await self.review()).status_code,409)
        self.journey.revision='changed-expected-revision'
        self.assertEqual((await self.review()).status_code,409)

    async def test_audit_fault_rolls_back_review_and_retry_commits_once(self):
        await self.submit()
        with closing(self.journey.store.connect()) as db:
            db.execute("CREATE TRIGGER audit_fault BEFORE INSERT ON events WHEN NEW.action='accepted' BEGIN SELECT RAISE(ABORT,'synthetic private fault'); END")
        response=await self.review()
        self.assertEqual(response.status_code,503)
        self.assertNotIn('private',response.text)
        row=JourneyStore(self.journey.store.path).get(self.nonce)
        self.assertEqual((row['state'],row['version']),('awaiting_review',1))
        with closing(self.journey.store.connect()) as db:db.execute('DROP TRIGGER audit_fault')
        self.assertEqual((await self.review()).status_code,200)
        with closing(self.journey.store.connect()) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM events WHERE action='accepted'").fetchone()[0],1)

    async def test_uncertain_finalization_retains_pending_and_blocks_automatic_resubmission(self):
        with patch.object(self.journey.store,'finish',side_effect=sqlite3.OperationalError('private fault')):
            self.assertEqual((await self.submit()).status_code,503)
        self.assertEqual(self.journey.store.get(self.nonce)['state'],'pending')
        self.assertEqual((await self.submit()).status_code,409)
        self.assertEqual(self.harness.backend.calls,1)

    async def test_cancellation_persists_caller_state_and_reraises(self):
        started=asyncio.Event()
        async def generate(*_args):
            started.set();await asyncio.Event().wait()
        self.journey.generate=generate
        request=asyncio.create_task(self.submit());await started.wait();request.cancel()
        with self.assertRaises(asyncio.CancelledError):await request
        self.assertEqual(self.journey.store.get(self.nonce)['state'],'cancelled')
        self.assertEqual((await self.submit()).json()['state'],'cancelled')

    async def test_gateway_receipt_cannot_be_attached_to_two_application_requests(self):
        first=(await self.submit()).json();self.nonce=uuid4().hex
        async def replay(*_args):
            return dict(gateway_request_id=first['gateway_request_id'],model_revision=first['model_revision'],
                        gateway_receipt='completed',output_sha256=first['output_sha256'],
                        output=json.dumps(first['proposal']))
        self.journey.generate=replay
        self.assertEqual((await self.submit()).status_code,503)
        self.assertEqual(self.journey.store.get(self.nonce)['state'],'pending')
        self.assertEqual((await self.submit()).status_code,409)

    def test_store_refuses_existing_or_foreign_database_and_repo_paths(self):
        with self.assertRaises(FileExistsError):JourneyStore(self.journey.store.path,create=True)
        foreign=self.root/'foreign.sqlite'
        with closing(sqlite3.connect(foreign)) as db,db:db.execute('CREATE TABLE unrelated(id INTEGER)')
        with self.assertRaises(ValueError):JourneyStore(foreign)
        with self.assertRaises(ValueError):JourneyStore(Path(__file__).resolve().parents[1]/'forbidden.sqlite',create=True)
        self.assertFalse((Path(__file__).resolve().parents[1]/'forbidden.sqlite').exists())
