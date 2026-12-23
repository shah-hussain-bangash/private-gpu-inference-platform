"""Current real manifest stays pending. Positive cases stub checker/review, not labels."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from pydantic import ValidationError

from platform_local import frozen_admission as admission
from platform_local.managed_gateway import build_managed_gateway, create_managed_app, fingerprint
from platform_local.platform_auth import LocalIdentity
from platform_local.release_evidence import canonical_digest
from test_operations_platform import configuration, OPS_HEADERS


class CountedBackend:
    def __init__(self):self.generations=0;self.readiness=0
    async def ready(self):self.readiness+=1;return True
    async def __call__(self,_request):self.generations+=1;yield 'synthetic'


class FrozenAdmissionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.suite_path=self.root/'protocol-suite.json'
        self.suite=dict(git_revision='a'*40,model_files={'synthetic.safetensors':'b'*64},
                        runtime_before={'runtime':'synthetic protocol metadata'})
        self.suite_path.write_text(json.dumps(self.suite))
        base=configuration()
        self.serving_fingerprint=fingerprint(base.revisions[1].model_dump(exclude={'upstream_token_env'}))
        self.requirement=dict(suite_path=str(self.suite_path),suite_sha256=sha256(self.suite_path.read_bytes()).hexdigest(),
            review_sha256=sha256((admission.ROOT/'evaluation/heldout-review-v2.json').read_bytes()).hexdigest(),
            evaluation_git_revision='a'*40,serving_fingerprint=self.serving_fingerprint,
            model_manifest_sha256=canonical_digest(self.suite['model_files']),
            runtime_snapshot_sha256=canonical_digest(self.suite['runtime_before']))
        _,freeze=admission.load_contract()
        self.protocol_decision=dict(decision='allow-local-quality',git_revision='a'*40,
            policy_sha256=admission.PINS['evaluation/workstation-quality-policy-v1.json'],
            candidate_prompt_sha256=freeze['prompt_rules_sha256'],
            gates={key:{'passed':True} for key in admission.REQUIRED_GATES},production_acceptance='not established')
        self.backend=CountedBackend()

    def app(self,*,requirements=None,mode='frozen-workstation-v1',**options):
        config=configuration(release_quality_mode=mode,frozen_quality=requirements if requirements is not None else {'candidate':self.requirement},**options)
        app=build_managed_gateway(config,self.root/'state.sqlite',LocalIdentity('app-test','operator-test'),
                                  backend_factory=lambda _spec:self.backend)
        self.store=app.state.release_store
        return app

    def client(self,app):
        client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic')
        self.addAsyncCleanup(client.aclose);return client

    async def action(self,client,name,generation,revision='candidate',**fields):
        return await client.post('/internal/releases/'+name,headers={**OPS_HEADERS,'X-Release-Generation':str(generation)},
                                 json=dict(revision=revision,**fields))

    def protocol_stubs(self):
        # Deliberate checker protocol simulation. Never write/approve a real review manifest.
        first=patch.object(admission,'require_review',return_value={'protocol_fixture':True})
        second=patch.object(admission,'decision',side_effect=lambda *_args,**_kwargs:deepcopy(self.protocol_decision))
        return first,second

    async def test_actual_pending_review_blocks_before_suite_open_or_model_request(self):
        self.suite_path.unlink();client=self.client(self.app())
        with patch('platform_local.managed_gateway.evaluate',new=AsyncMock(side_effect=AssertionError('legacy fallback'))):
            response=await self.action(client,'validate',0)
        self.assertEqual(response.status_code,422)
        self.assertEqual(response.json()['validation']['reason'],'frozen_independent_review_pending')
        self.assertIsNone(self.store.status()['approval'])
        self.assertEqual(self.backend.generations,0)
        self.assertEqual(self.backend.readiness,0)
        self.assertNotIn(str(self.root),response.text)

    async def test_missing_requirement_blocks_all_unmapped_candidates(self):
        client=self.client(self.app(requirements={}))
        for revision in ('candidate','regressed'):
            generation=self.store.status()['generation']
            response=await self.action(client,'validate',generation,revision)
            self.assertEqual(response.status_code,422)
            self.assertEqual(response.json()['validation']['reason'],'frozen_requirement_missing')
        self.assertEqual(self.backend.generations,0)

    async def test_candidate_promote_and_canary_require_frozen_validation_before_readiness(self):
        client=self.client(self.app(requirements={},canary={'max_percent':25,'minimum_samples':5}))
        self.assertEqual((await self.action(client,'promote',0)).status_code,409)
        self.assertEqual((await self.action(client,'canary',0,percent=5)).status_code,409)
        self.assertEqual(self.backend.readiness,0)

    async def test_protocol_success_replays_before_promotion_without_generation(self):
        client=self.client(self.app())
        first,second=self.protocol_stubs()
        with first,second as checker:
            response=await self.action(client,'validate',0)
            self.assertEqual(response.status_code,200,response.text)
            detail=response.json()['validation']
            self.assertEqual(detail['validation_mode'],'frozen-workstation-v1')
            self.assertNotIn('quality_evidence',detail)
            self.assertNotIn('dataset_sha256',detail)
            self.assertFalse(detail['frozen_evidence']['production_acceptance'])
            self.assertEqual((await self.action(client,'promote',1)).status_code,200)
            self.assertGreaterEqual(checker.call_count,3)
        self.assertEqual(self.backend.generations,0)

    async def test_each_failed_or_missing_gate_and_truthy_flag_is_blocked(self):
        gate=admission.FrozenAdmission({'candidate':admission.FrozenRequirement(**self.requirement)})
        first,second=self.protocol_stubs()
        original=deepcopy(self.protocol_decision)
        with first,second:
            for key in admission.REQUIRED_GATES:
                self.protocol_decision=deepcopy(original);self.protocol_decision['gates'][key]['passed']=False
                with self.assertRaises(admission.FrozenAdmissionError):gate.admit('candidate',self.serving_fingerprint)
                self.protocol_decision['gates'][key]['passed']=1
                with self.assertRaises(admission.FrozenAdmissionError):gate.admit('candidate',self.serving_fingerprint)
                del self.protocol_decision['gates'][key]
                with self.assertRaises(admission.FrozenAdmissionError):gate.admit('candidate',self.serving_fingerprint)

    async def test_mapping_digest_and_evaluation_revision_mismatches_are_blocked(self):
        for change in ({'suite_sha256':'f'*64},{'model_manifest_sha256':'f'*64},
                       {'runtime_snapshot_sha256':'f'*64},{'evaluation_git_revision':'b'*40},
                       {'review_sha256':'f'*64},{'serving_fingerprint':'f'*64}):
            gate=admission.FrozenAdmission({'candidate':admission.FrozenRequirement(**{**self.requirement,**change})})
            first,second=self.protocol_stubs()
            with first,second,self.assertRaises(admission.FrozenAdmissionError):gate.admit('candidate',self.serving_fingerprint)

    async def test_contract_and_verifier_drift_are_rejected_without_editing_project_artifacts(self):
        gate=admission.FrozenAdmission({'candidate':admission.FrozenRequirement(**self.requirement)})
        changed={**admission.PINS,'evaluation/workstation-quality-policy-v1.json':'f'*64}
        with patch.dict(admission.PINS,changed),self.assertRaises(admission.FrozenAdmissionError) as caught:
            gate.admit('candidate',self.serving_fingerprint)
        self.assertEqual(caught.exception.code,'frozen_contract_changed')
        with patch.object(gate,'source_hashes',return_value={}),self.assertRaises(admission.FrozenAdmissionError) as caught:
            gate.admit('candidate',self.serving_fingerprint)
        self.assertEqual(caught.exception.code,'frozen_verifier_changed')

    async def test_duplicate_review_fields_are_rejected_before_review_checker(self):
        raw=b'{"status":"pending","status":"approved"}'
        requirement=admission.FrozenRequirement(**{**self.requirement,'review_sha256':sha256(raw).hexdigest()})
        gate=admission.FrozenAdmission({'candidate':requirement})
        actual=admission.bounded_bytes
        def read(path,limit):
            return raw if Path(path)==admission.ROOT/'evaluation/heldout-review-v2.json' else actual(path,limit)
        with patch.object(admission,'bounded_bytes',side_effect=read),patch.object(admission,'require_review') as checker:
            with self.assertRaises(admission.FrozenAdmissionError):gate.admit('candidate',self.serving_fingerprint)
        checker.assert_not_called()

    async def test_suite_drift_revokes_protocol_approval_and_restore_does_not_revive(self):
        client=self.client(self.app());first,second=self.protocol_stubs()
        with first,second:
            (await self.action(client,'validate',0)).raise_for_status()
            raw=self.suite_path.read_bytes();self.suite_path.write_bytes(raw+b'\n')
            self.assertEqual((await self.action(client,'promote',1)).status_code,409)
            self.assertIsNone(self.store.status()['approval'])
            self.suite_path.write_bytes(raw)
            self.assertEqual((await self.action(client,'promote',2)).status_code,409)

    async def test_review_becoming_unavailable_revokes_existing_protocol_approval(self):
        client=self.client(self.app());first,second=self.protocol_stubs()
        with first,second:(await self.action(client,'validate',0)).raise_for_status()
        self.assertEqual((await self.action(client,'promote',1)).status_code,409)
        self.assertIsNone(self.store.status()['approval'])
        self.assertEqual(self.backend.generations,0)

    async def test_drift_during_readiness_blocks_final_switch(self):
        client=self.client(self.app());first,second=self.protocol_stubs()
        async def ready():self.suite_path.write_bytes(self.suite_path.read_bytes()+b'\n');return True
        self.backend.ready=ready
        with first,second:
            (await self.action(client,'validate',0)).raise_for_status()
            self.assertEqual((await self.action(client,'promote',1)).status_code,409)
        self.assertEqual(self.store.status()['active'],'stable')

    async def test_frozen_canary_routes_active_when_evidence_disappears(self):
        client=self.client(self.app(canary={'max_percent':25,'minimum_samples':5}));first,second=self.protocol_stubs()
        with first,second:
            (await self.action(client,'validate',0)).raise_for_status()
            (await self.action(client,'canary',1,percent=5)).raise_for_status()
            self.suite_path.unlink()
            with patch('platform_local.managed_gateway.canary_bucket',return_value=0):
                response=await client.post('/v1/chat/completions',headers={'Authorization':'Bearer app-test'},
                    json={'model':'local-test','messages':[{'role':'user','content':'synthetic'}]})
            self.assertEqual(response.headers['X-Model-Revision'],'stable')
            self.assertIsNone(self.store.status()['canary'])

    async def test_legacy_approval_cannot_be_reused_in_frozen_mode(self):
        from rehearsal.operations_demo import FixtureRevision
        legacy=build_managed_gateway(configuration(),self.root/'state.sqlite',LocalIdentity('app-test','operator-test'),
                                     backend_factory=lambda _spec:FixtureRevision('stable'))
        client=self.client(legacy);(await self.action(client,'validate',0)).raise_for_status()
        frozen=self.client(self.app())
        self.assertEqual((await self.action(frozen,'promote',1)).status_code,409)
        self.assertIsNone(self.store.status()['approval'])

    async def test_mode_cannot_be_downgraded_through_release_request(self):
        client=self.client(self.app())
        response=await self.action(client,'validate',0,release_quality_mode='legacy-rehearsal')
        self.assertEqual(response.status_code,400)
        self.assertEqual(self.store.status()['generation'],0)

    async def test_protocol_rollback_survives_unavailable_frozen_evidence(self):
        client=self.client(self.app());first,second=self.protocol_stubs()
        with first,second:
            (await self.action(client,'validate',0)).raise_for_status()
            (await self.action(client,'promote',1)).raise_for_status()
        self.suite_path.unlink()
        self.assertEqual((await self.action(client,'rollback',2,'stable')).status_code,200)
        self.assertEqual(self.store.status()['active'],'stable')

    def test_config_paths_unknown_targets_and_legacy_mode_requirements_are_rejected(self):
        for change in ({'suite_path':'relative.json'},{'suite_path':str(admission.ROOT/'forbidden.json')},
                       {'suite_sha256':True},{'review_sha256':'not-a-digest'}):
            with self.assertRaises(ValidationError):admission.FrozenRequirement(**{**self.requirement,**change})
        with self.assertRaises(ValidationError):configuration(frozen_quality={'candidate':self.requirement})
        with self.assertRaises(ValidationError):configuration(release_quality_mode='frozen-workstation-v1',frozen_quality={'missing':self.requirement})

    def test_deployment_requirement_rejects_legacy_before_gateway_or_database_initialization(self):
        path=self.root/'config.json';path.write_text(configuration().model_dump_json())
        with patch.dict(os.environ,{'PLATFORM_CONFIG':str(path),'PLATFORM_REQUIRE_FROZEN_ADMISSION':'1'},clear=True),\
             patch('platform_local.managed_gateway.build_managed_gateway') as build:
            with self.assertRaisesRegex(ValueError,'Frozen workstation admission'):create_managed_app()
        build.assert_not_called()
