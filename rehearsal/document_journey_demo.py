"""Synthetic in-process document/task/gateway/review circuit. Never starts a model/service."""

import argparse
import asyncio
from dataclasses import dataclass
import json
from pathlib import Path
import tempfile
from uuid import uuid4

import httpx

from platform_local.document_journey import DocumentJourney, JourneyStore, Span, SyntheticDocument, create_document_journey_app
from platform_local.gateway import create_app
from platform_local.operations_store import OperationsStore
from platform_local.release_store import ReleaseStore
from platform_local.task_contract import CONTRACT_DIGEST
from platform_local.workloads import WorkloadLimiter, WorkloadPolicy
from rehearsal.report_store import checked_output


ROOT=Path(__file__).resolve().parents[1]
APP_HEADERS={'Authorization':'Bearer synthetic-reader'}
REVIEW_HEADERS={'Authorization':'Bearer synthetic-reviewer'}


def documents():
    return [SyntheticDocument(id='synthetic-'+language,version='v1',language=language,field='total',
        source=source,readers=frozenset({'fixture-reader'}),reviewers=frozenset({'fixture-reviewer'}),
        spans=(Span(value=value,quote=source),))
        for language,source,value in [('en','Total: AED 20.','AED 20'),('ar','الإجمالي: ٢٠ درهماً.','٢٠ درهماً')]]


class SyntheticBackend:
    def __init__(self,registry):
        self.documents={doc.source:doc for doc in registry}
        self.calls=0
        self.output=None

    async def __call__(self,request):
        self.calls+=1
        if self.output is not None:
            yield self.output
            return
        doc=self.documents[json.loads(request.messages[1].content)['source']]
        yield json.dumps(
            dict(value=doc.spans[0].value,quote=doc.spans[0].quote),ensure_ascii=False)


async def identity(request,role):
    token=request.headers.get('Authorization')
    return {('Bearer synthetic-reader','inference'):'fixture-reader',
            ('Bearer synthetic-reviewer','review'):'fixture-reviewer',
            ('Bearer synthetic-other','inference'):'fixture-other',
            ('Bearer synthetic-reader','review'):'fixture-reader'}.get((token,role))


@dataclass
class Fixture:
    journey: DocumentJourney
    application: object
    gateway_client: httpx.AsyncClient
    backend: SyntheticBackend
    operations: OperationsStore

    async def close(self):
        await self.gateway_client.aclose()


async def fixture(directory):
    directory=checked_output(directory,ROOT)
    directory.mkdir()  # Exclusive run namespace, no adoption of an existing private database.
    docs=documents();backend=SyntheticBackend(docs)
    with (directory/'gateway.sqlite').open('xb'):
        pass
    operations=OperationsStore(ReleaseStore(directory/'gateway.sqlite','local-stable',{'local-stable':'synthetic'}))
    async def authenticate(request):
        request.state.workload_subject='fixture-service'
        return request.headers.get('Authorization')=='Bearer synthetic-service'
    async def observe(observation):
        await asyncio.to_thread(operations.observe,observation)
    gateway=create_app(backend=backend,authenticate=authenticate,observe=observe,public_model='documents',
        workloads=WorkloadLimiter([WorkloadPolicy(name='document-journey',subject='fixture-service',max_inflight=2,
            requests_per_minute=100,max_output_tokens=128,allowed_models=['documents'],allowed_tasks=['extract_fields'],
            require_task_contract=True)]))
    client=httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway),base_url='http://synthetic-gateway.invalid',
                            headers={'Authorization':'Bearer synthetic-service'})
    async def lookup(nonce):return await asyncio.to_thread(operations.request_receipt,nonce)
    try:
        journey=DocumentJourney(JourneyStore(directory/'journey.sqlite',create=True),docs,client,lookup,
                                model='documents',revision='local-stable',workload='document-journey')
        return Fixture(journey,create_document_journey_app(journey,identity),client,backend,operations)
    except BaseException:
        await client.aclose()
        raise


async def run(directory):
    harness=await fixture(directory)
    traces=[]
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=harness.application),base_url='http://synthetic-app.invalid') as client:
            for doc in documents():
                nonce=uuid4().hex
                response=await client.post(f'/documents/{doc.id}/requests',headers=APP_HEADERS,
                    json=dict(application_request_id=nonce,response_language=doc.language))
                response.raise_for_status();pending=response.json()
                assert pending['state']=='awaiting_review' and pending['citation_status']=='verified'
                reviewed=await client.post(f'/requests/{nonce}/review',headers=REVIEW_HEADERS,
                    json=dict(version=pending['version'],decision='accept',note='Synthetic role simulation, not human acceptance.'))
                reviewed.raise_for_status()
                reopened=JourneyStore(harness.journey.store.path).get(nonce)
                assert reopened['state']=='accepted' and reopened['version']==2
                traces.append({key:reopened[key] for key in ('application_request_id','document_id','document_version',
                    'document_digest','gateway_request_id','model_revision','task','contract_sha256','response_language',
                    'gateway_workload','journey_sha256','gateway_receipt','citation_status','state','version','synthetic','independent_acceptance')})
        return dict(schema_version=1,mode='synthetic-ASGI-document-journey',language_cases={'en':1,'ar':1},
            traces=traces,gateway_calls=harness.backend.calls,contract_sha256=CONTRACT_DIGEST,
            reviewer='simulated fixture role; no actual human or independent acceptance',real_model_requests=0,
            live_staging=False,overall_release='block')
    finally:await harness.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private-directory',type=Path)
    args=parser.parse_args()
    if args.private_directory:
        result=asyncio.run(run(args.private_directory))
    else:
        with tempfile.TemporaryDirectory() as temporary:
            result=asyncio.run(run(Path(temporary)/'run'))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
