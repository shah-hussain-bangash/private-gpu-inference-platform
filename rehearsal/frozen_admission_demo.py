"""Actual pending-review/missing-evidence refusals; no checker stubs or inference."""

import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

import httpx

from platform_local.frozen_admission import PINS, ROOT
from platform_local.managed_gateway import PlatformConfig, build_managed_gateway, create_managed_app, fingerprint
from platform_local.platform_auth import LocalIdentity
from rehearsal.report_store import checked_output


class NoInferenceBackend:
    def __init__(self):self.generations=0;self.readiness=0
    async def ready(self):self.readiness+=1;return True
    async def __call__(self,_request):self.generations+=1;raise AssertionError('No inference authorized.');yield ''


async def run(directory):
    directory=checked_output(directory,ROOT);directory.mkdir()
    config=PlatformConfig.model_validate(dict(initial_revision='stable',minimum_en='1',minimum_ar='1',
        code_revision='f'*40,release_quality_mode='frozen-workstation-v1',canary={'max_percent':25,'minimum_samples':5},
        revisions=[dict(name=name,origin=f'http://127.0.0.1:{8800+index}',served_model='synthetic',
            model_digest='sha256:'+str(index)*64,runtime_digest='sha256:'+'0'*64)
            for index,name in enumerate(('stable','candidate','unmapped'),1)]))
    review_raw=(ROOT/'evaluation/heldout-review-v2.json').read_bytes();review=json.loads(review_raw)
    assert review['status']=='pending' and review['reviewed_pair_count']==0
    backend=NoInferenceBackend();steps=[]
    for scenario in ('missing-requirement','pending-independent-review'):
        selected=config.model_copy(deep=True)
        if scenario=='pending-independent-review':
            from platform_local.frozen_admission import FrozenRequirement
            selected.frozen_quality={'candidate':FrozenRequirement(suite_path=str(directory/'not-created-final-suite.json'),
                suite_sha256='0'*64,review_sha256=sha256(review_raw).hexdigest(),evaluation_git_revision='f'*40,
                serving_fingerprint=fingerprint(config.revisions[1].model_dump(exclude={'upstream_token_env'})),
                model_manifest_sha256='0'*64,runtime_snapshot_sha256='0'*64)}
        app=build_managed_gateway(selected,directory/(scenario+'.sqlite'),LocalIdentity('synthetic-app','synthetic-operator'),
                                  backend_factory=lambda _spec:backend)
        store=app.state.release_store
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic.invalid') as client:
            for action,fields,expected in [('validate',{},422),('promote',{},409),('canary',{'percent':5},409)]:
                response=await client.post('/internal/releases/'+action,headers={'Authorization':'Bearer synthetic-operator',
                    'X-Release-Generation':str(store.status()['generation'])},json={'revision':'candidate',**fields})
                assert response.status_code==expected
                body=response.json();state=store.status()
                reason=body.get('validation',{}).get('reason') or body.get('error',{}).get('category')
                steps.append(dict(scenario=scenario,action=action,status=response.status_code,reason=reason,
                                  generation=state['generation'],active=state['active'],approval_present=state['approval'] is not None))
            assert state['active']=='stable' and state['approval'] is None and state['canary'] is None
            event=store.history(0,10)[-1]
            expected_reason='frozen_requirement_missing' if scenario=='missing-requirement' else 'frozen_independent_review_pending'
            assert event['detail']['reason']==expected_reason and event['detail']['passed'] is False
    legacy_path=directory/'legacy-config.json'
    legacy=config.model_copy(update={'release_quality_mode':'legacy-rehearsal'})
    legacy_path.write_text(legacy.model_dump_json())
    with patch.dict(os.environ,{'PLATFORM_CONFIG':str(legacy_path),'PLATFORM_REQUIRE_FROZEN_ADMISSION':'1'},clear=True):
        try:create_managed_app()
        except ValueError as error:assert 'Frozen workstation admission' in str(error)
        else:raise AssertionError('Deployment requirement accepted legacy mode.')
    assert backend.generations==0 and backend.readiness==0
    assert not (directory/'not-created-final-suite.json').exists()
    return dict(schema_version=1,scope='actual frozen admission refusals against unchanged pending manifest; synthetic backend never invoked',
        steps=steps,release_quality_mode='frozen-workstation-v1',legacy_factory_rejected_when_required=True,
        review_status=review['status'],reviewed_pair_count=review['reviewed_pair_count'],required_pair_count=review['required_pair_count'],
        review_sha256=sha256(review_raw).hexdigest(),frozen_contract_pins=PINS,
        candidate_readiness_calls=backend.readiness,model_generation_calls=backend.generations,
        real_model_requests=0,final_heldout_inference=False,positive_checker_stubs_used=False,
        descriptor_uses_placeholder_future_suite_digests=True,final_suite_present=False,
        declared_config_revision_is_synthetic=True,production_acceptance=False,overall_release='block')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--private-directory',type=Path)
    args=parser.parse_args()
    if args.private_directory:result=asyncio.run(run(args.private_directory))
    else:
        with tempfile.TemporaryDirectory() as temp:result=asyncio.run(run(Path(temp)/'run'))
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
