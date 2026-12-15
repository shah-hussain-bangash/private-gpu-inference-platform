"""Opt-in quota cleanup checks in a new, dedicated disposable PostgreSQL DB."""

import asyncio
import json
import os
import unittest

from platform_local.shared_state import PostgresReleaseStore
from platform_local.workloads import SharedWorkloadLimiter
import test_workload_completion as fixtures


def require_fixture(settings,enabled):
    if (enabled!='1' or set(settings)-{'host','port','dbname','user','password','sslmode','sslrootcert'}
            or settings.get('host')!='localhost' or settings.get('port')!='55432'
            or settings.get('dbname')!='gpuops_quota_cleanup' or settings.get('sslmode')!='verify-full'
            or not settings.get('sslrootcert')):
        raise ValueError('Requires dedicated disposable PostgreSQL quota fixture.')


class PostgresCompletionTests(unittest.IsolatedAsyncioTestCase):
    def test_target_guard(self):
        good=dict(host='localhost',port='55432',dbname='gpuops_quota_cleanup',user='postgres',
                  password='synthetic',sslmode='verify-full',sslrootcert='/fixture/ca.crt')
        require_fixture(good,'1')
        for change in ({'host':'private.invalid'},{'host':'localhost,other'},{'port':'5432'},
                       {'dbname':'inference'},{'sslmode':'require'},{'sslrootcert':''},
                       {'hostaddr':'127.0.0.1'},{'options':'-c search_path=other'}):
            with self.subTest(change=change),self.assertRaises(ValueError):require_fixture(good|change,'1')
        for enabled in (None,'0','true'):
            with self.assertRaises(ValueError):require_fixture(good,enabled)

    @unittest.skipUnless(os.getenv('PLATFORM_TEST_POSTGRES_QUOTA_DSN'),'Requires dedicated disposable PostgreSQL quota fixture.')
    async def test_two_instances_keep_first_charge_and_release_only_owned_request(self):
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
        dsn=os.environ['PLATFORM_TEST_POSTGRES_QUOTA_DSN']
        require_fixture(conninfo_to_dict(dsn),os.getenv('GPUOPS_DISPOSABLE_POSTGRES_QUOTA_FIXTURE'))
        with psycopg.connect(dsn,autocommit=True,connect_timeout=3) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n "
                "ON n.oid=c.relnamespace WHERE n.nspname='public'").fetchone()[0],0)
        store=PostgresReleaseStore(dsn,'stable',{'stable':'fixture'})
        first=SharedWorkloadLimiter([fixtures.policy()],store,10)
        peer=SharedWorkloadLimiter([fixtures.policy()],store,10)
        workload=first.get('fixture')
        for request_id in ('first','second'):
            self.assertEqual(await first.admit(workload,request_id,reserved_tokens=20),(None,0))
        await first.complete(workload,'first',actual_tokens=20)
        await asyncio.gather(*(peer.complete(peer.get('fixture'),'first',actual_tokens=0) for _ in range(8)))
        await peer.complete(peer.get('fixture'),'unknown',actual_tokens=0)
        self.assertEqual(peer.summary()[0]['tokens_last_day'],40)
        self.assertEqual(peer.summary()[0]['inflight'],1)
        self.assertEqual((await peer.admit(peer.get('fixture'),'third',reserved_tokens=1))[0],
                         'workload_token_budget_exceeded')
        with self.assertRaises(ValueError):await first.complete(workload,'second',actual_tokens=-1)
        await peer.complete(peer.get('fixture'),'second',actual_tokens=0)
        reopened=SharedWorkloadLimiter([fixtures.policy()],PostgresReleaseStore(dsn,'stable',{'stable':'fixture'}),10)
        self.assertEqual(reopened.summary()[0]['inflight'],0)
        self.assertEqual(reopened.summary()[0]['tokens_last_day'],40)
        print(json.dumps(dict(schema_version=1,scope='Synthetic PostgreSQL quota cleanup; not model or recovery acceptance',
                              passed=True,instances=2,duplicate_completion_calls=8,
                              tokens_retained=40,inflight_after_reopen=0)))
