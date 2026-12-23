"""Opt-in revocation transaction fault in a new loopback-only PostgreSQL database."""

import json
import os
from time import time
import unittest

from platform_local.canary import CanaryPolicy
from platform_local.release_store import ReleaseConflict
from platform_local.shared_state import PostgresReleaseStore, SharedStateUnavailable


def require_fixture(settings,enabled):
    if (enabled!='1' or set(settings)-{'host','port','dbname','user','password','sslmode','sslrootcert'}
            or settings.get('host')!='localhost' or settings.get('port')!='55432'
            or settings.get('dbname')!='gpuops_evidence_fault' or settings.get('sslmode')!='verify-full'
            or not settings.get('sslrootcert')):
        raise ValueError('Requires the dedicated disposable PostgreSQL evidence fixture.')


class PostgresEvidenceTests(unittest.TestCase):
    def test_target_guard_refuses_other_or_ambiguous_databases(self):
        good=dict(host='localhost',port='55432',dbname='gpuops_evidence_fault',user='postgres',
                  password='synthetic',sslmode='verify-full',sslrootcert='/synthetic/ca.crt')
        require_fixture(good,'1')
        for change in ({'host':'remote.invalid'},{'host':'localhost,other'},{'dbname':'inference'},{'port':'5432'},
                       {'sslmode':'require'},{'sslrootcert':''},{'hostaddr':'127.0.0.1'},{'options':'-c search_path=other'}):
            with self.subTest(change=change),self.assertRaises(ValueError):require_fixture({**good,**change},'1')
        for enabled in (None,'0','true'):
            with self.assertRaises(ValueError):require_fixture(good,enabled)

    @unittest.skipUnless(os.getenv('PLATFORM_TEST_POSTGRES_EVIDENCE_DSN'),'Requires dedicated disposable PostgreSQL evidence fixture.')
    def test_revocation_audit_fault_rolls_back_and_retry_is_persisted_once(self):
        import psycopg
        from psycopg.conninfo import conninfo_to_dict
        dsn=os.environ['PLATFORM_TEST_POSTGRES_EVIDENCE_DSN']
        require_fixture(conninfo_to_dict(dsn),os.getenv('GPUOPS_DISPOSABLE_POSTGRES_EVIDENCE_FIXTURE'))
        report=dict(schema_version=1,scope='Synthetic PostgreSQL evidence revocation transaction, not model or recovery acceptance',
                    passed=False,checks={})
        try:
            with psycopg.connect(dsn,autocommit=True,connect_timeout=3) as db:
                self.assertEqual(db.execute('SELECT current_schema()').fetchone()[0],'public')
                for table in ('pg_class','pg_proc'):
                    self.assertEqual(db.execute(f"SELECT count(*) FROM {table} AS c JOIN pg_namespace AS n "
                        "ON n.oid=c."+('relnamespace' if table=='pg_class' else 'pronamespace')+
                        " WHERE n.nspname='public'").fetchone()[0],0)
                report['checks']['empty_target_before_initialization']=True
                self.assertTrue(db.execute('SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()').fetchone()[0])
                report['checks']['verified_tls_connection']=True
                report['server_version_num']=int(db.execute('SHOW server_version_num').fetchone()[0])
            revisions={'stable':'synthetic-stable','candidate':'synthetic-candidate'}
            store=PostgresReleaseStore(dsn,'stable',revisions)
            store.record_validation(0,actor='fixture-validator',detail=dict(passed=True,revision='candidate',
                policy='synthetic-policy',fingerprint=revisions['candidate'],checked_at=int(time())))
            store.set_canary(1,actor='fixture-promoter',revision='candidate',percent=5,policy='synthetic-policy',
                             ttl=600,limits=CanaryPolicy(max_percent=25,minimum_samples=5))
            before,history=store.status(),store.history(0,20)
            with self.assertRaises(ReleaseConflict):store.invalidate_evidence(1,actor='fixture-guard')
            self.assertEqual(store.status(),before)
            report['checks']['stale_generation_preserves_state']=True
            ticket=store.begin_evidence_check(2)
            self.assertIsNone(PostgresReleaseStore(dsn,'stable',revisions).begin_evidence_check(2))
            with self.assertRaisesRegex(ReleaseConflict,'candidate_evidence_check_pending'):
                store.switch(2,action='promote',actor='fixture-promoter',revision='candidate',
                             policy='synthetic-policy',ttl=600,limits=CanaryPolicy(max_percent=25,minimum_samples=5))
            before=store.status()
            self.assertEqual(before['approval']['evidence_check_pending'],ticket)
            report['checks']['committed_primary_intent_blocks_peer_promotion']=True
            def drop_fault():
                with store.write() as db:
                    db.execute('DROP TRIGGER IF EXISTS reject_evidence_event ON release_events')
                    db.execute('DROP FUNCTION IF EXISTS reject_evidence_event()')
            with store.write() as db:
                db.execute("CREATE FUNCTION reject_evidence_event() RETURNS trigger LANGUAGE plpgsql AS $$ "
                           "BEGIN RAISE EXCEPTION 'synthetic revocation audit fault'; END; $$")
                db.execute("CREATE TRIGGER reject_evidence_event BEFORE INSERT ON release_events FOR EACH ROW "
                           "WHEN (NEW.action='evidence_invalidated') EXECUTE FUNCTION reject_evidence_event()")
            self.addCleanup(drop_fault)
            with self.assertRaises(SharedStateUnavailable) as raised:store.invalidate_evidence(2,actor='fixture-guard')
            self.assertIsInstance(raised.exception.__cause__,psycopg.errors.RaiseException)
            self.assertEqual(raised.exception.__cause__.sqlstate,'P0001')
            report['fault']=dict(application_exception='SharedStateUnavailable',driver_sqlstate='P0001')
            reopened=PostgresReleaseStore(dsn,'stable',revisions)
            self.assertEqual(reopened.status(),before);self.assertEqual(reopened.history(0,20),history)
            report['checks']['audit_fault_preserves_approval_canary_generation_and_history']=True
            self.assertEqual(reopened.status()['approval']['evidence_check_pending'],ticket)
            report['checks']['primary_intent_survives_failed_revocation_and_reopen']=True
            drop_fault();revoked=store.invalidate_evidence(2,actor='fixture-guard')
            self.assertEqual(revoked,dict(generation=3,active='stable',previous=None,approval=None,canary=None))
            final=PostgresReleaseStore(dsn,'stable',revisions)
            self.assertEqual(final.status(),revoked)
            events=final.history(0,20)
            self.assertEqual([row['action'] for row in events],['validate','canary_set','evidence_invalidated'])
            self.assertEqual(events[-1]['detail'],{'reason':'release_evidence_changed'})
            report['checks']['retry_persists_revocation_and_single_audit_event']=True
            with self.assertRaises(ReleaseConflict):store.invalidate_evidence(2,actor='fixture-guard')
            self.assertEqual(final.status(),revoked);self.assertEqual(final.history(0,20),events)
            report['checks']['stale_retry_preserves_final_state']=True
            report['final_state']=revoked;report['passed']=True
        except Exception as error:
            report['error_type']=type(error).__name__;raise
        finally:print(json.dumps(report,sort_keys=True))
