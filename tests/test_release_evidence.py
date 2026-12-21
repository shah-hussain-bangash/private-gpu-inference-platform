"""Temporary legacy datasets and synthetic backends; no final held-out inference."""

import asyncio
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import httpx

from platform_local import release_evidence as binding
from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.release_store import ReleaseConflict
from rehearsal.evaluate import DATASETS, PROMPT_VARIANTS
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration, APP_HEADERS, OPS_HEADERS


class EvidenceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name);self.dataset=self.root/'legacy.json'
        self.original=DATASETS['bilingual-holdout-v1'].read_bytes();self.dataset.write_bytes(self.original)
        self.sources=self.root/'source-mirror'
        for name in binding.SOURCE_FILES:
            path=self.sources/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes((binding.ROOT/name).read_bytes())
        for p in (patch.object(binding,'ROOT',self.sources),patch.dict(DATASETS,{'bilingual-holdout-v1':self.dataset})):
            p.start();self.addCleanup(p.stop)
        self.backends={name:FixtureRevision('stable') for name in ('stable','candidate','regressed')}
        self.app=self.build()
        self.client=self.client_for(self.app)
        self.store=self.app.state.release_store

    def build(self,**options):
        self.config=configuration(**options)
        return build_managed_gateway(self.config,self.root/'state.sqlite',LocalIdentity('app-test','operator-test'),
            backend_factory=lambda spec:self.backends[spec.name])

    def client_for(self,app):
        client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic')
        self.addAsyncCleanup(client.aclose)
        return client

    async def release(self,action,generation,**fields):
        return await self.client.post('/internal/releases/'+action,headers={**OPS_HEADERS,'X-Release-Generation':str(generation)},
            json={'revision':'candidate',**fields})

    async def approve(self):
        response=await self.release('validate',self.store.status()['generation'])
        self.assertEqual(response.status_code,200,response.text[:300])
        return response.json()['validation']

    async def infer(self):
        return await self.client.post('/v1/chat/completions',headers=APP_HEADERS,
            json={'model':'local-test','messages':[{'role':'user','content':'synthetic'}],'max_tokens':1})

    def tamper(self,modify):
        approval=deepcopy(self.store.status()['approval']);modify(approval)
        with self.store.write() as db:db.execute('UPDATE release_state SET approval=? WHERE id=1',(json.dumps(approval),))

    async def test_valid_approval_retains_bound_report_and_reopens_for_promotion(self):
        detail=await self.approve();evidence=detail['quality_evidence']
        self.assertEqual(evidence['binding']['prompt_variant'],'baseline')
        self.assertEqual(evidence['report_sha256'],binding.canonical_digest(evidence['report']))
        self.assertNotIn('synthetic_observed_output',json.dumps(evidence))
        reopened=self.build();self.client=self.client_for(reopened)
        self.assertEqual((await self.release('promote',1)).status_code,200)
        self.assertEqual(self.store.status()['active'],'candidate')

    async def test_dataset_drift_revokes_approval_and_restoring_bytes_does_not_revive_it(self):
        await self.approve();self.dataset.write_bytes(self.original+b'\n')
        response=await self.release('promote',1)
        self.assertEqual(response.status_code,409)
        self.assertEqual(response.json()['error']['category'],'release_evidence_changed')
        self.assertIsNone(self.store.status()['approval'])
        self.assertEqual(self.store.status()['active'],'stable')
        self.dataset.write_bytes(self.original)
        self.assertEqual((await self.release('promote',2)).status_code,409)
        self.assertEqual(self.build().state.release_store.status()['generation'],2)
        self.assertEqual(self.store.history(0,10)[-1]['action'],'evidence_invalidated')

    async def test_changed_source_or_live_prompt_blocks_candidate_promotion(self):
        for kind in ('source','prompt'):
            await self.approve();generation=self.store.status()['generation']
            if kind=='source':
                source=self.sources/'rehearsal/release_gate.py';original=source.read_bytes();source.write_bytes(original+b'\n')
                response=await self.release('promote',generation);source.write_bytes(original)
            else:
                changed={**PROMPT_VARIANTS['baseline'],'citation':'changed synthetic instruction'}
                with patch.dict(PROMPT_VARIANTS,{'baseline':changed}):response=await self.release('promote',generation)
            self.assertEqual(response.status_code,409)
            self.assertIsNone(self.store.status()['approval'])

    async def test_dataset_missing_blocks_and_does_not_echo_path(self):
        await self.approve();self.dataset.unlink()
        response=await self.release('promote',1)
        self.assertEqual(response.status_code,409)
        self.assertNotIn(str(self.dataset),response.text)
        self.assertIsNone(self.store.status()['approval'])

    async def test_report_digest_and_revision_identity_mismatch_are_rejected(self):
        def model_mismatch(approval):
            saved=approval['quality_evidence'];saved['report']['model']='unrelated-model'
            saved['report_sha256']=binding.canonical_digest(saved['report'])
        for change in (lambda a:a['quality_evidence'].update(report_sha256='f'*64),
                       lambda a:a['quality_evidence'].update(revision_fingerprint='different'),
                       lambda a:a.pop('quality_evidence'),model_mismatch):
            await self.approve();generation=self.store.status()['generation'];self.tamper(change)
            self.assertEqual((await self.release('promote',generation)).status_code,409)
            self.assertIsNone(self.store.status()['approval'])

    async def test_self_consistent_but_failing_report_cannot_authorize_promotion(self):
        await self.approve()
        def modify(approval):
            saved=approval['quality_evidence'];report=saved['report']
            report['cases'][0]['exact_match']=False
            # Even recomputing the document digest cannot satisfy replayed counts/thresholds.
            saved['report_sha256']=binding.canonical_digest(report)
        self.tamper(modify)
        self.assertEqual((await self.release('promote',1)).status_code,409)
        self.assertIsNone(self.store.status()['approval'])

    async def test_prompt_report_mismatch_blocks_validation(self):
        from platform_local import managed_gateway
        actual=managed_gateway.evaluate
        async def wrong(*args,**kwargs):
            report=await actual(*args,**kwargs);report['prompt_rules_sha256']='f'*64
            return report
        with patch.object(managed_gateway,'evaluate',side_effect=wrong):
            response=await self.release('validate',0)
        self.assertEqual(response.status_code,422)
        self.assertIsNone(self.store.status()['approval'])

    async def test_drift_during_validation_clears_prior_approval(self):
        await self.approve()
        from platform_local import managed_gateway
        actual=managed_gateway.evaluate
        async def change(*args,**kwargs):
            report=await actual(*args,**kwargs);self.dataset.write_bytes(self.original+b'\n')
            return report
        with patch.object(managed_gateway,'evaluate',side_effect=change):response=await self.release('validate',1)
        self.assertEqual(response.status_code,422)
        self.assertIsNone(self.store.status()['approval'])

    async def test_drift_during_readiness_is_rechecked_before_switch(self):
        await self.approve()
        async def ready():self.dataset.write_bytes(self.original+b'\n');return True
        self.backends['candidate'].ready=ready
        self.assertEqual((await self.release('promote',1)).status_code,409)
        self.assertEqual(self.store.status()['active'],'stable')

    async def test_canary_start_rejects_stale_evidence_and_route_returns_stable_after_drift(self):
        self.app=self.build(canary={'max_percent':25,'minimum_samples':5});self.client=self.client_for(self.app)
        await self.approve()
        self.assertEqual((await self.release('canary',1,percent=5)).status_code,200)
        self.dataset.write_bytes(self.original+b'\n')
        with patch('platform_local.managed_gateway.canary_bucket',return_value=0):response=await self.infer()
        self.assertEqual(response.headers['X-Model-Revision'],'stable')
        state=self.store.status();self.assertIsNone(state['canary']);self.assertIsNone(state['approval'])
        self.assertEqual(state['generation'],3)
        self.dataset.write_bytes(self.original)
        await self.approve();self.dataset.write_bytes(self.original+b'\n')
        self.assertEqual((await self.release('canary',4,percent=5)).status_code,409)

    async def test_audit_failure_does_not_route_candidate_and_retains_unconfirmed_revocation(self):
        self.app=self.build(canary={'max_percent':25,'minimum_samples':5});self.client=self.client_for(self.app)
        await self.approve();(await self.release('canary',1,percent=5)).raise_for_status()
        before=self.store.status()
        with self.store.write() as db:
            db.execute("CREATE TRIGGER invalidate_fault BEFORE INSERT ON release_events WHEN NEW.action='evidence_invalidated' "
                       "BEGIN SELECT RAISE(ABORT,'synthetic private fault'); END")
        self.dataset.write_bytes(self.original+b'\n')
        with patch('platform_local.managed_gateway.canary_bucket',return_value=0):response=await self.infer()
        self.assertEqual(response.headers['X-Model-Revision'],'stable')
        held = self.store.status()
        self.assertIn("evidence_check_pending", held["approval"])
        original_approval = dict(held["approval"])
        original_approval.pop("evidence_check_pending")
        self.assertEqual({**held, "approval": original_approval}, before)
        self.dataset.write_bytes(self.original)
        with patch('platform_local.managed_gateway.canary_bucket',return_value=0):restored=await self.infer()
        self.assertEqual(restored.headers['X-Model-Revision'],'stable')
        with self.store.write() as db:db.execute('DROP TRIGGER invalidate_fault')
        await self.infer();self.assertIsNone(self.store.status()['approval'])

    async def test_background_guard_revokes_changed_evidence_without_candidate_traffic(self):
        self.app=self.build(canary={'max_percent':25,'minimum_samples':5},monitoring_interval_seconds=2)
        self.client=self.client_for(self.app)
        await self.approve();(await self.release('canary',1,percent=5)).raise_for_status()
        self.dataset.write_bytes(self.original+b'\n')
        async with self.app.router.lifespan_context(self.app):
            for _ in range(40):
                if self.store.status()['approval'] is None:break
                await asyncio.sleep(.025)
        self.assertIsNone(self.store.status()['approval'])
        self.assertIsNone(self.store.status()['canary'])

    async def test_rollback_is_available_when_evaluation_inputs_are_stale(self):
        await self.approve();(await self.release('promote',1)).raise_for_status()
        self.dataset.write_bytes(self.original+b'\n')
        response=await self.client.post('/internal/releases/rollback',headers={**OPS_HEADERS,'X-Release-Generation':'2'},
                                        json={'revision':'stable'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.store.status()['active'],'stable')

    async def test_caller_config_mutation_does_not_change_captured_policy_or_validation(self):
        self.config.max_output_tokens=1;self.config.code_revision='b'*40
        detail=await self.approve()
        self.assertEqual(detail['quality_evidence']['report']['max_output_tokens'],64)
        self.assertEqual(detail['quality_evidence']['report']['git_revision'],'a'*40)

    async def test_non_boolean_pass_flag_is_never_an_approval(self):
        for passed in ('true',1,[],{'passed':True}):
            generation=self.store.status()['generation']
            self.store.record_validation(generation,actor='fixture',detail={'revision':'candidate','passed':passed})
            self.assertIsNone(self.store.status()['approval'])

    async def test_revocation_generation_and_audit_are_atomic(self):
        await self.approve();before=self.store.status()
        with self.assertRaises(ReleaseConflict):self.store.invalidate_evidence(0,actor='fixture')
        with self.store.write() as db:
            db.execute("CREATE TRIGGER evidence_fault BEFORE INSERT ON release_events WHEN NEW.action='evidence_invalidated' "
                       "BEGIN SELECT RAISE(ABORT,'synthetic fault'); END")
        with self.assertRaises(sqlite3.IntegrityError):self.store.invalidate_evidence(1,actor='fixture')
        self.assertEqual(self.store.status(),before)
        with self.store.write() as db:db.execute('DROP TRIGGER evidence_fault')
        self.store.invalidate_evidence(1,actor='fixture')
        self.assertIsNone(self.build().state.release_store.status()['approval'])
