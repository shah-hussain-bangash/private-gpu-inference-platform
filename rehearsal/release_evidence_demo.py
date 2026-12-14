"""Isolated legacy release-control circuit; synthetic backend, no frozen final inference."""

import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import httpx

from platform_local.managed_gateway import PlatformConfig, build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from rehearsal.evaluate import DATASETS
from rehearsal.operations_demo import FixtureRevision
from rehearsal.report_store import checked_output


ROOT=Path(__file__).resolve().parents[1]


async def run(directory):
    directory=checked_output(directory,ROOT);directory.mkdir()
    original=DATASETS['bilingual-holdout-v1'].read_bytes()
    dataset=directory/'legacy.json';dataset.write_bytes(original)
    config=PlatformConfig.model_validate(dict(initial_revision='stable',minimum_en='1',minimum_ar='1',
        code_revision='f'*40,revisions=[dict(name=name,origin=f'http://127.0.0.1:{8800+index}',served_model='synthetic',
            model_digest='sha256:'+str(index)*64,runtime_digest='sha256:'+'0'*64)
            for index,name in enumerate(('stable','candidate'),1)]))
    with patch.dict(DATASETS,{'bilingual-holdout-v1':dataset}):
        app=build_managed_gateway(config,directory/'state.sqlite',LocalIdentity('synthetic-app','synthetic-operator'),
                                  backend_factory=lambda _spec:FixtureRevision('stable'))
        store=app.state.release_store;steps=[]
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://synthetic.invalid') as client:
            async def action(name,generation,target='candidate'):
                response=await client.post('/internal/releases/'+name,json={'revision':target},headers={
                    'Authorization':'Bearer synthetic-operator','X-Release-Generation':str(generation)})
                state=store.status()
                steps.append(dict(action=name,status=response.status_code,generation=state['generation'],active=state['active'],
                    approval_present=state['approval'] is not None,canary_present=state['canary'] is not None))
                return response
            (await action('validate',0)).raise_for_status()
            bound=store.status()['approval']['quality_evidence']
            dataset.write_bytes(original+b'\n')
            assert (await action('promote',1)).status_code==409
            assert store.status()['approval'] is None
            dataset.write_bytes(original)
            assert (await action('promote',2)).status_code==409
            (await action('validate',2)).raise_for_status()
            (await action('promote',3)).raise_for_status()
            dataset.write_bytes(original+b'\n')
            (await action('rollback',4,'stable')).raise_for_status()
            assert store.status()['active']=='stable'
        reopened=build_managed_gateway(config,directory/'state.sqlite',LocalIdentity('synthetic-app','synthetic-operator'),
            backend_factory=lambda _spec:FixtureRevision('stable')).state.release_store
        # Reopen checks persistence only; the copied dataset is still deliberately changed.
        assert reopened.status()['generation']==5 and reopened.status()['active']=='stable'
        return dict(schema_version=1,mode='synthetic-legacy-release-evidence-circuit',steps=steps,
            events=[dict(action=row['action'],generation=row['generation']) for row in reopened.history(0,20)],
            prompt_variant=bound['binding']['prompt_variant'],dataset_sha256=sha256(original).hexdigest(),
            report_sha256=bound['report_sha256'],source_lf_sha256=bound['binding']['source_lf_sha256'],
            declared_config_revision_is_synthetic=True,real_model_requests=0,frozen_final_evaluation=False,
            production_acceptance=False,overall_release='block')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--private-directory',type=Path)
    args=parser.parse_args()
    if args.private_directory:result=asyncio.run(run(args.private_directory))
    else:
        with tempfile.TemporaryDirectory() as temp:result=asyncio.run(run(Path(temp)/'run'))
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
