"""Owned gateway crash and caller-directed standby rehearsal; synthetic CPU traffic only."""

import argparse
import asyncio
from collections import Counter
from contextlib import AsyncExitStack, aclosing
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import secrets
import socket
import tempfile
from time import perf_counter

import httpx

from platform_local.benchmark import FIXTURES, sample
from platform_local.vllm_backend import event_data
from rehearsal.evaluate import DATASETS
from rehearsal.local_acceptance import source_fingerprint
from rehearsal.loopback import git_revision, start_server
from rehearsal.managed_loopback import release, wait_ready

# Fixed fixture wire prompt; avoid importing an environment-configured fixture app in the caller.
HOLD_PROMPT = "Fixture: hold stream until release"


class CheckFailed(RuntimeError):
    pass


def require(value, code):
    if not value:
        raise CheckFailed(code)


def fixture_environment(extra):
    # Do not inherit real deployment/catalog/identity/telemetry configuration into owned fixtures.
    base = {key:value for key,value in os.environ.items()
            if not key.startswith(('PLATFORM_','LOCAL_','VLLM_','FIXTURE_','GPUOPS_','PG','OTEL_'))}
    return {**base,**extra}


def postgres_fixture_dsn():
    require(os.environ.get('GPUOPS_DISPOSABLE_POSTGRES_FIXTURE')=='1','disposable_fixture_flag_required')
    from psycopg import connect
    from psycopg.conninfo import conninfo_to_dict
    dsn=os.environ['GPUOPS_GATEWAY_FAILOVER_DSN']
    parsed=conninfo_to_dict(dsn)
    require(parsed.get('dbname')=='gpuops_gateway_failover'
            and parsed.get('host') in ('localhost','127.0.0.1')
            and parsed.get('sslmode')=='verify-full','dedicated_loopback_fixture_required')
    with connect(dsn) as db:
        count=db.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'").fetchone()[0]
    require(count==0,'postgres_fixture_must_be_empty')
    return dsn


async def observe_probe(client, fixture, *, phase, gateway, expected_revision):
    started=perf_counter()
    observed={}
    def metadata(status, headers):
        observed.update(http_status=status, request_id=headers.get('X-Request-ID'),
                        observed_revision=headers.get('X-Model-Revision'))
    language,outcome,first,total,exact=await sample(client,fixture,max_tokens=16,observe_response=metadata)
    return {'phase':phase,'gateway':gateway,'language':language,'outcome':outcome,'exact':exact,
            **observed,'revision_correct':observed.get('observed_revision')==expected_revision,
            'first_delta_ms':round(first*1000,3) if first is not None else None,
            'completion_ms':round(total*1000,3) if total is not None else None,
            'observed_duration_ms':round((perf_counter()-started)*1000,3),
            'expected_revision':expected_revision}


async def interrupted_tail(events):
    observed=[]
    try:
        async with asyncio.timeout(3):
            async for item in events:
                event=json.loads(item)
                observed.append(event.get('type'))
    except httpx.HTTPError:
        return {'outcome':'transport_interruption','completion_observed':'completed' in observed,'replayed':False,'observed_event_types':observed}
    except TimeoutError:
        return {'outcome':'observer_timeout','completion_observed':'completed' in observed,'replayed':False,'observed_event_types':observed}
    outcome = ('completed' if 'completed' in observed else 'gateway_terminal_failure'
               if any(kind in ('generation_timeout','backend_failure') for kind in observed) else 'incomplete_stream')
    return {'outcome':outcome,'completion_observed':'completed' in observed,'replayed':False,
            'observed_event_types':observed}


def summarize(probes):
    completed=[row for row in probes if row['outcome']=='completed']
    durations=sorted(row['completion_ms'] for row in completed)
    return {'attempted':len(probes),'completed':len(completed),'exact':sum(row['exact'] for row in completed),
            'outcomes':dict(Counter(row['outcome'] for row in probes)),
            'completion_ms':{f'p{int(q*100)}':durations[max(0,math.ceil(q*len(durations))-1)] if durations else None
                             for q in (.5,.95)},
            'latency_scope':'Completed synthetic probes only; includes client/network overhead; not a capacity benchmark.'}


async def rehearse(*, postgres=False):
    revision,revision_source=git_revision()
    fingerprint=source_fingerprint()
    report={'schema_version':1,'status':'failed','git_revision':revision,'revision_source':revision_source,
        'code_source_sha256':fingerprint,'started_at_utc':datetime.now(timezone.utc).isoformat(),
        'provenance':'owned-loopback-gateway-processes-and-deterministic-CPU-model-fixtures',
        'state_backend':'disposable-PostgreSQL' if postgres else 'temporary-same-host-SQLite-WAL',
        'routing_scope':'Caller selects the known standby for subsequent new requests after observing one failed probe.',
        'automatic_request_retries':0,'declared_local_fault_to_standby_objective_seconds':3,
        'objective_scope':'Local engineering check, not a production SLO or zero-interruption claim.',
        'probe_trace':[],'not_demonstrated':['ingress/load-balancer failover','host/node/zone loss',
            'database failover','GPU model recovery','full service recovery','production zero downtime'],
        'heldout_status':'pending independent review; not queried'}
    phase='preflight'
    tail_task=None
    try:
        require(os.name=='posix','posix_host_required')
        dsn=postgres_fixture_dsn() if postgres else ''
        async with AsyncExitStack() as stack:
            root=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='gateway-crash-')))
            upstreams=[]
            config={'initial_revision':'stable','code_revision':revision,'minimum_en':'1','minimum_ar':'1',
                'category_minima':{'citation':'1','abstention':'1'},'max_concurrent':4,
                'request_timeout_seconds':6,'validation_timeout_seconds':30,'revisions':[]}
            for number,name in enumerate(('stable','candidate'),1):
                process,address=await start_server(stack,'rehearsal.protocol_fixture:app',
                    socket.create_server(('127.0.0.1',0)),environment=fixture_environment({
                        'FIXTURE_DATASET':str(DATASETS['bilingual-holdout-v1']),
                        'FIXTURE_HOLD_ORIGIN':'original','FIXTURE_HOLD_MARKER':str(root/'never-resumed')}))
                upstreams.append(process)
                config['revisions'].append({'name':name,'origin':f'http://127.0.0.1:{address[1]}',
                    'served_model':'synthetic-fixture','model_digest':f'sha256:{number:064x}',
                    'runtime_digest':f'sha256:{0:064x}'})
            config_path=root/'platform.json';config_path.write_text(json.dumps(config),encoding='utf-8')
            app_token,ops_token=secrets.token_urlsafe(24),secrets.token_urlsafe(24)
            env=fixture_environment({'PLATFORM_CONFIG':str(config_path),'PLATFORM_STATE_DB':str(root/'state.sqlite3'),
                'PLATFORM_POSTGRES_DSN':dsn,'PLATFORM_AUTH_MODE':'local',
                'LOCAL_GATEWAY_TOKEN':app_token,'LOCAL_RELEASE_TOKEN':ops_token})
            async def gateway():
                process,address=await start_server(stack,'platform_local.managed_gateway:create_managed_app',
                    socket.create_server(('127.0.0.1',0)),factory=True,environment=env)
                client=await stack.enter_async_context(httpx.AsyncClient(base_url=f'http://127.0.0.1:{address[1]}',
                    headers={'Authorization':'Bearer '+app_token},trust_env=False,
                    timeout=httpx.Timeout(3,connect=.5)))
                operator=await stack.enter_async_context(httpx.AsyncClient(base_url=f'http://127.0.0.1:{address[1]}',
                    headers={'Authorization':'Bearer '+ops_token},trust_env=False,timeout=35))
                await wait_ready(client,process)
                return process,client,operator
            phase='gateway_startup'
            primary,a,ops_a=await gateway()
            standby,b,ops_b=await gateway()
            phase='prepare_shared_release'
            await release(ops_a,'validate','candidate',0)
            await release(ops_a,'promote','candidate',1)
            async def state(operator,active,previous,generation):
                value=(await operator.get('/internal/releases')).raise_for_status().json()
                observed={key:value[key] for key in ('active','previous','generation')}
                report.setdefault('state_trace',[]).append({'phase':phase,'observed':observed,
                    'expected':{'active':active,'previous':previous,'generation':generation}})
                require((value['active'],value['previous'],value['generation'])==(active,previous,generation),
                        'shared_release_state_mismatch')
                return observed
            report['standby_state_before_fault']=await state(ops_b,'candidate','stable',2)
            async def probe(client,fixture,phase,gateway_name,expected='candidate'):
                row=await observe_probe(client,fixture,phase=phase,gateway=gateway_name,expected_revision=expected)
                report['probe_trace'].append(row)
                return row
            for fixture in FIXTURES:
                row=await probe(b,fixture,'standby_warmup','standby')
                require(row['outcome']=='completed' and row['exact'] and row['revision_correct'],'standby_warmup_failed')
            for index in range(6):
                row=await probe(a,FIXTURES[index%2],'primary_baseline','primary')
                require(row['outcome']=='completed' and row['exact'] and row['revision_correct'],'baseline_probe_failed')
            phase='primary_process_fault'
            report['partial_stream']={'attempted':True,'first_delta_observed':False,'completion_observed':False,'replayed':False}
            async with a.stream('POST','/v1/chat/completions',json={'model':'local-test','stream':True,
                    'max_tokens':16,'messages':[{'role':'user','content':HOLD_PROMPT}]}) as response:
                require(response.status_code==200,'held_stream_not_admitted')
                async with aclosing(event_data(response)) as events:
                    first=json.loads(await anext(events))
                    require(first.get('type')=='delta' and first.get('delta')=='begin:original'
                            and first.get('request_id')==response.headers.get('X-Request-ID'),'held_stream_not_observed')
                    report['partial_stream'].update(first_delta_observed=True,request_id_present=bool(response.headers.get('X-Request-ID')))
                    tail_task=asyncio.create_task(interrupted_tail(events))
                    try:
                        fault_start=perf_counter()
                        primary.kill()
                        await asyncio.wait_for(primary.wait(),5)
                        report['fault']={'kind':'SIGKILL of owned primary gateway only','primary_return_code':primary.returncode}
                        failed=await probe(a,FIXTURES[0],'caller_failure_detection','primary')
                        report['fault']['first_failed_probe_seconds']=round(perf_counter()-fault_start,4)
                        require(failed['outcome']!='completed','dead_primary_probe_unexpectedly_completed')
                        phase='caller_directed_standby'
                        for index in range(12):
                            row=await probe(b,FIXTURES[index%2],'standby_after_fault','standby')
                            require(row['outcome']=='completed' and row['exact'] and row['revision_correct'],'standby_probe_failed')
                            if index==0:
                                report['fault']['first_exact_standby_seconds']=round(perf_counter()-fault_start,4)
                            await asyncio.sleep(.025)
                        report['partial_stream'].update(await tail_task)
                        require(report['partial_stream']['outcome'] in ('transport_interruption','incomplete_stream')
                                and not report['partial_stream']['completion_observed'],'partial_stream_outcome_unverified')
                    finally:
                        if not tail_task.done():
                            tail_task.cancel()
                            try:await tail_task
                            except asyncio.CancelledError:pass
            require(standby.returncode is None and all(p.returncode is None for p in upstreams),'unaffected_process_exited')
            report['surviving_gateway_and_model_fixtures_remained_alive']=True
            report['standby_state_after_fault']=await state(ops_b,'candidate','stable',2)
            phase='replacement_gateway'
            replacement,c,ops_c=await gateway()
            report['replacement_state']=await state(ops_c,'candidate','stable',2)
            for fixture in FIXTURES:
                row=await probe(c,fixture,'replacement_gateway','replacement')
                require(row['outcome']=='completed' and row['exact'] and row['revision_correct'],'replacement_probe_failed')
            phase='rollback_via_survivor'
            await release(ops_b,'rollback','stable',2)
            report['replacement_state_after_rollback']=await state(ops_c,'stable',None,3)
            for label,client in [('standby',b),('replacement',c)]:
                for fixture in FIXTURES:
                    row=await probe(client,fixture,'rollback_verification',label,'stable')
                    require(row['outcome']=='completed' and row['exact'] and row['revision_correct'],'rollback_probe_failed')
            audit=(await ops_c.get('/internal/releases/history')).raise_for_status().json()['events']
            require([e['action'] for e in audit]==['validate','promote','rollback'],'release_audit_mismatch')
            report['release_audit']=[{'generation':e['generation'],'action':e['action']} for e in audit]
            report['replacement_and_standby_alive_before_cleanup']=replacement.returncode is None and standby.returncode is None
            require(report['replacement_and_standby_alive_before_cleanup'],'required_process_exited_before_cleanup')
            report['fault']['local_objective_met']=report['fault']['first_exact_standby_seconds']<=3
            require(report['fault']['local_objective_met'],'local_failover_objective_missed')
            report['status']='passed'
    except Exception as error:
        report.update(failed_phase=phase,failure_type=type(error).__name__,
                      failure_code=str(error) if isinstance(error,CheckFailed) else 'operation_failed')
    finally:
        if tail_task is not None and not tail_task.done():
            tail_task.cancel()
            try:await tail_task
            except asyncio.CancelledError:pass
        report['code_source_unchanged']=fingerprint==source_fingerprint()
        report['finished_at_utc']=datetime.now(timezone.utc).isoformat()
        report['probe_summary_including_warmup']=summarize(report['probe_trace'])
        partial=report.get('partial_stream',{})
        attempts=len(report['probe_trace'])+int(partial.get('attempted',False))
        completions=report['probe_summary_including_warmup']['completed']+int(partial.get('completion_observed',False))
        report['application_request_accounting']={'attempted_including_warmup_and_held_stream':attempts,
            'completed':completions,'not_completed':attempts-completions,
            'scope':'Forced dead-primary probe and interrupted held stream are counted as losses, never replayed.'}
        report['probe_summary_excluding_warmup']=summarize([r for r in report['probe_trace'] if r['phase']!='standby_warmup'])
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--postgres-fixture',action='store_true',help='Dedicated guarded CI PostgreSQL database only.')
    args=parser.parse_args()
    report=asyncio.run(rehearse(postgres=args.postgres_fixture))
    print(json.dumps(report,indent=2))
    return int(report['status']!='passed' or not report['code_source_unchanged'])


if __name__=='__main__':
    raise SystemExit(main())
