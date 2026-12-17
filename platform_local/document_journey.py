"""Opt-in synthetic document workflow; no upload, live integration or release authority."""

import asyncio
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from time import time
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

from platform_local.citation_verification import Fact, SourceFact, verify_citation
from platform_local.task_contract import CONTRACT_DIGEST, CONTRACT_VERSION
from rehearsal.evidence_json import strict_loads
from rehearsal.report_store import checked_output


ROOT = Path(__file__).resolve().parents[1]
JOURNEY_DIGEST = sha256(Path(__file__).read_bytes()).hexdigest()
NAME = Annotated[str,Field(pattern=r'^[a-z0-9][a-z0-9-]{0,62}$')]
NONCE = Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')]
PRINCIPAL = Annotated[str,Field(min_length=1,max_length=200)]
APP_ID = 0x4A524E59


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid',strict=True,frozen=True)


class Span(StrictModel):
    value: str = Field(min_length=1,max_length=128)
    quote: str = Field(min_length=1,max_length=512)


class SyntheticDocument(StrictModel):
    id: NAME
    version: NAME
    language: Literal['en','ar']
    field: NAME
    source: str = Field(min_length=1,max_length=3000)
    readers: frozenset[PRINCIPAL] = Field(min_length=1,max_length=32)
    reviewers: frozenset[PRINCIPAL] = Field(min_length=1,max_length=32)
    spans: tuple[Span,...] = Field(max_length=16)
    provenance: Literal['synthetic-author-defined-unreviewed'] = 'synthetic-author-defined-unreviewed'

    @model_validator(mode='after')
    def check_spans(self):
        if not self.source.strip() or any(not subject.strip() or not subject.isprintable()
                                         for subject in self.readers|self.reviewers):
            raise ValueError('Invalid trusted document registry.')
        if any(span.quote not in self.source or span.value not in span.quote for span in self.spans):
            raise ValueError('Canonical spans must occur verbatim in the synthetic source.')
        return self

    def digest(self):
        payload=self.model_dump(mode='json')
        payload.update(readers=sorted(self.readers),reviewers=sorted(self.reviewers))
        return sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


class Submission(StrictModel):
    application_request_id: NONCE
    response_language: Literal['en','ar']


class Review(StrictModel):
    version: int = Field(ge=0)
    decision: Literal['accept','reject']
    note: str = Field(min_length=1,max_length=300)


class Proposal(StrictModel):
    value: str | None = Field(max_length=128)
    quote: str | None = Field(max_length=512)


class JourneyError(Exception):
    def __init__(self,code,status=409):
        self.code,self.status=code,status


class JourneyStore:
    """Dedicated SQLite file. Never create/migrate a gateway or existing foreign database."""
    def __init__(self,path,*,create=False):
        self.path=checked_output(path,ROOT)
        if create:
            with self.path.open('xb'):
                pass
            with closing(self.connect()) as db:
                db.executescript(f'''
                    PRAGMA application_id={APP_ID}; PRAGMA user_version=1;
                    CREATE TABLE requests(id TEXT PRIMARY KEY, payload TEXT NOT NULL, state TEXT NOT NULL,
                        version INTEGER NOT NULL, gateway_request_id TEXT UNIQUE);
                    CREATE TABLE events(seq INTEGER PRIMARY KEY, request_id TEXT NOT NULL REFERENCES requests(id),
                        actor TEXT NOT NULL, action TEXT NOT NULL, at REAL NOT NULL);
                ''')
        with closing(self.connect()) as db:
            if db.execute('PRAGMA application_id').fetchone()[0]!=APP_ID or db.execute('PRAGMA user_version').fetchone()[0]!=1:
                raise ValueError('Not a supported dedicated journey database.')

    def connect(self):
        db=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=1,isolation_level=None)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        return db

    @contextmanager
    def write(self):
        db=self.connect()
        try:
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def get(self,request_id,db=None):
        if db is None:
            own=self.connect()
            try:return self.get(request_id,own)
            finally:own.close()
        row=db.execute('SELECT * FROM requests WHERE id=?',(request_id,)).fetchone()
        return {**strict_loads(row['payload']),'state':row['state'],'version':row['version']} if row else None

    def reserve(self,payload):
        with self.write() as db:
            existing=self.get(payload['application_request_id'],db)
            if existing:return existing
            if db.execute('SELECT count(*) FROM requests').fetchone()[0]>=1000:
                raise JourneyError('journey_capacity',503)
            db.execute('INSERT INTO requests VALUES(?,?,?,0,NULL)',
                       (payload['application_request_id'],json.dumps(payload),'pending'))
            db.execute('INSERT INTO events(request_id,actor,action,at) VALUES(?,?,?,?)',
                       (payload['application_request_id'],payload['owner'],'reserved',time()))
        return None

    def finish(self,request_id,version,state,payload,actor):
        with self.write() as db:
            current=self.get(request_id,db)
            if not current or current['version']!=version:
                raise JourneyError('journey_version_conflict')
            db.execute('UPDATE requests SET payload=?,state=?,version=version+1,gateway_request_id=? WHERE id=?',
                       (json.dumps(payload),state,payload.get('gateway_request_id'),request_id))
            db.execute('INSERT INTO events(request_id,actor,action,at) VALUES(?,?,?,?)',(request_id,actor,state,time()))
        return self.get(request_id)


class DocumentJourney:
    def __init__(self,store,documents,gateway,receipt_lookup,*,model,revision,workload,timeout=5):
        if not .1<=timeout<=10 or len(documents)>100:
            raise ValueError('Explicit bounded synthetic journey configuration required.')
        self.store,self.documents,self.gateway,self.receipt_lookup=store,{d.id:d for d in documents},gateway,receipt_lookup
        if len(self.documents)!=len(documents):raise ValueError('Duplicate synthetic document IDs.')
        self.model,self.revision,self.workload,self.timeout=model,revision,workload,timeout

    def document(self,document_id,actor,*,review=False):
        doc=self.documents.get(document_id)
        permitted=doc.reviewers if doc and review else (doc.readers|doc.reviewers if doc else ())
        if doc is None or actor not in permitted:raise JourneyError('document_not_found',404)
        return doc

    def read(self,request_id,actor,*,review=False):
        row=self.store.get(request_id)
        if row is None:raise JourneyError('request_not_found',404)
        doc=self.document(row['document_id'],actor,review=review)
        if not review and row['owner']!=actor and actor not in doc.reviewers:
            raise JourneyError('request_not_found',404)
        if (row['document_digest']!=doc.digest() or row['contract_sha256']!=CONTRACT_DIGEST
                or row['journey_sha256']!=JOURNEY_DIGEST or row['model']!=self.model
                or row['expected_model_revision']!=self.revision or row['gateway_workload']!=self.workload):
            raise JourneyError('document_or_contract_changed')
        return row,doc

    async def submit(self,document_id,submission,actor):
        doc=self.document(document_id,actor)
        if actor not in doc.readers:raise JourneyError('document_not_found',404)
        payload=dict(application_request_id=submission.application_request_id,owner=actor,document_id=doc.id,
                     document_digest=doc.digest(),document_version=doc.version,response_language=submission.response_language,
                     task='extract_fields',contract_sha256=CONTRACT_DIGEST,journey_sha256=JOURNEY_DIGEST,
                     model=self.model,expected_model_revision=self.revision,gateway_workload=self.workload,
                     synthetic=True,independent_acceptance=False)
        existing=self.store.reserve(payload)
        if existing:
            old,_=self.read(submission.application_request_id,actor)
            if any(old.get(k)!=v for k,v in payload.items()):raise JourneyError('request_identity_conflict')
            if old['state']=='pending':raise JourneyError('request_in_progress_or_uncertain')
            return old
        state='failed';cancel=None;correlation={}
        try:
            async with asyncio.timeout(self.timeout):
                data=await self.generate(doc,submission.response_language,correlation)
            current=self.document(doc.id,actor)
            if current.digest()!=doc.digest():raise JourneyError('document_or_contract_changed')
            payload.update(data)
            proposal=Proposal.model_validate(strict_loads(data['output']))
            payload.pop('output')
            payload['proposal']=proposal.model_dump()
            if proposal.value is None and proposal.quote is None:
                state='abstained';payload['citation_status']='not_provided'
            else:
                evidence=[SourceFact('S1',Fact(doc.id,doc.field,item.value)) for item in doc.spans]
                status=verify_citation('S1',Fact(doc.id,doc.field,proposal.value),evidence) if proposal.value is not None else 'invalid'
                span_ok=any(item.value==proposal.value and item.quote==proposal.quote for item in doc.spans)
                payload['citation_status']='verified' if status=='verified' and span_ok else 'unverified'
                state='awaiting_review' if payload['citation_status']=='verified' else 'needs_correction'
        except BaseException as error:
            payload.update(correlation)
            payload.pop('output',None)
            if isinstance(error,(KeyboardInterrupt,SystemExit,asyncio.CancelledError)):cancel=error
            payload['failure_category']=error.code if isinstance(error,JourneyError) else (
                'cancelled' if cancel else 'gateway_timeout' if isinstance(error,TimeoutError) else 'gateway_or_output_failure')
            state='cancelled' if cancel else 'failed'
        self.store.finish(submission.application_request_id,0,state,payload,actor)
        if cancel:raise cancel
        return self.read(submission.application_request_id,actor)[0]

    async def generate(self,doc,language,correlation=None):
        question=(f'Extract the fields value and quote for {doc.field}. Copy the complete supporting source sentence into quote.'
                  if language=='en' else f'استخرج الحقلين value وquote للحقل {doc.field}. انسخ الجملة الداعمة كاملة في quote.')
        async with self.gateway.stream('POST','/v1/tasks/completions',json=dict(model=self.model,task='extract_fields',
                response_language=language,question=question,source=doc.source,max_tokens=128,stream=False)) as response:
            if response.status_code!=200:raise JourneyError('gateway_rejected')
            header=response.headers
            nonce=header.get('X-Request-ID','')
            if (not re.fullmatch('[a-f0-9]{32}',nonce) or header.get('X-Model-Revision')!=self.revision
                    or header.get('X-Inference-Task')!='extract_fields' or header.get('X-Response-Language')!=language
                    or header.get('X-Task-Contract')!=CONTRACT_VERSION or header.get('X-Task-Contract-SHA256')!=CONTRACT_DIGEST
                    or header.get('X-Task-Quality-Status')!='unaccepted'):
                raise JourneyError('gateway_correlation_mismatch')
            receipt=await self.receipt_lookup(nonce)
            if receipt!=dict(request_id=nonce,revision=self.revision,outcome='completed',workload=self.workload):
                raise JourneyError('gateway_receipt_mismatch')
            if correlation is not None:
                correlation.update(gateway_request_id=nonce,model_revision=self.revision,gateway_receipt='completed')
            raw=bytearray()
            async for block in response.aiter_bytes():
                raw.extend(block)
                if len(raw)>65536:raise JourneyError('gateway_body_too_large')
            body=strict_loads(raw)
            if (not isinstance(body,dict) or 'error' in body or body.get('object')!='chat.completion'
                    or body.get('id')!='chatcmpl-'+nonce or body.get('model')!=self.model
                    or not isinstance(body.get('choices'),list) or len(body['choices'])!=1):
                raise JourneyError('gateway_body_mismatch')
            choice=body['choices'][0]
            if (not isinstance(choice,dict) or type(choice.get('index')) is not int or choice['index']!=0
                    or choice.get('finish_reason')!='stop'):
                raise JourneyError('gateway_body_mismatch')
            message=choice.get('message')
            if (not isinstance(message,dict) or message.get('role')!='assistant'
                    or any(message.get(field) is not None for field in ('refusal','tool_calls','function_call'))):
                raise JourneyError('gateway_body_mismatch')
            output=message.get('content')
            if not isinstance(output,str) or len(output)>4096:raise JourneyError('invalid_proposal')
            return dict(gateway_request_id=nonce,model_revision=self.revision,gateway_receipt='completed',
                        output_sha256=sha256(output.encode()).hexdigest(),output=output)

    def review(self,request_id,decision,actor):
        row,doc=self.read(request_id,actor,review=True)
        if actor==row['owner']:raise JourneyError('independent_reviewer_required',403)
        if row['version']!=decision.version or row['state'] not in ('awaiting_review','needs_correction','abstained'):
            raise JourneyError('journey_version_conflict')
        if decision.decision=='accept' and (row['state']!='awaiting_review' or row.get('citation_status')!='verified'):
            raise JourneyError('unverified_citation')
        payload={k:v for k,v in row.items() if k not in ('state','version')}
        payload.update(reviewer=actor,review_note=decision.note)
        return self.store.finish(request_id,decision.version,'accepted' if decision.decision=='accept' else 'rejected',payload,actor)


def create_document_journey_app(journey,identity):
    """Separate opt-in app. Identity must verify inference/review roles; no caller-supplied actor."""
    app=FastAPI()

    @app.exception_handler(JourneyError)
    async def problem(_request,error):
        return JSONResponse({'error':{'code':error.code}},status_code=error.status)

    @app.exception_handler(sqlite3.Error)
    async def unavailable(_request,_error):
        return JSONResponse({'error':{'code':'journey_state_unavailable'}},status_code=503)

    async def actor(request,role):
        subject=await identity(request,role)
        if not subject:raise JourneyError('unauthorized',401)
        return subject

    async def body(request,schema):
        try:
            async with asyncio.timeout(5):
                raw=bytearray()
                async for block in request.stream():
                    raw.extend(block)
                    if len(raw)>4096:raise JourneyError('body_too_large',413)
                return schema.model_validate(strict_loads(raw))
        except (ValueError,TypeError):raise JourneyError('invalid_request',400) from None
        except TimeoutError:raise JourneyError('body_timeout',408) from None

    @app.post('/documents/{document_id}/requests')
    async def submit(document_id:str,request:Request):
        subject=await actor(request,'inference')
        return await journey.submit(document_id,await body(request,Submission),subject)

    @app.get('/requests/{request_id}')
    async def read(request_id:str,request:Request):
        subject=await identity(request,'inference') or await actor(request,'review')
        return journey.read(request_id,subject)[0]

    @app.post('/requests/{request_id}/review')
    async def review(request_id:str,request:Request):
        subject=await actor(request,'review')
        return journey.review(request_id,await body(request,Review),subject)

    return app
