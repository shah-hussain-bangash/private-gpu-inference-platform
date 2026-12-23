"""Opt-in PostgreSQL rollback fault in a new, dedicated loopback CI database."""

from contextlib import closing
import json
import os
from time import time
import unittest

from platform_local.canary import CanaryPolicy
from platform_local.operations_store import OperationsStore
from platform_local.release_store import ReleaseConflict
from platform_local.shared_state import PostgresReleaseStore, SharedStateUnavailable


def require_fixture(settings, enabled):
    allowed = {'host','port','dbname','user','password','sslmode','sslrootcert'}
    if (enabled != '1' or set(settings) - allowed
            or settings.get('host') != 'localhost' or settings.get('port') != '55432'
            or settings.get('dbname') != 'gpuops_rollback_fault'
            or settings.get('sslmode') != 'verify-full' or not settings.get('sslrootcert')):
        raise ValueError('Requires the dedicated disposable PostgreSQL rollback fixture.')


class PostgresRollbackTests(unittest.TestCase):
    def test_fixture_target_guard(self):
        good = dict(host='localhost',port='55432',dbname='gpuops_rollback_fault',
                    user='postgres',password='fixture-only',sslmode='verify-full',sslrootcert='/fixture/ca.crt')
        require_fixture(good,'1')
        for change in ({'host':'database.example'},{'host':'localhost,other'},
                       {'port':'5432'},{'dbname':'inference'},{'sslmode':'require'},
                       {'sslrootcert':''},{'hostaddr':'192.0.2.1'},{'service':'shared'},
                       {'options':'-c search_path=other'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                require_fixture({**good,**change},'1')
        for enabled in (None,'0','true'):
            with self.subTest(enabled=enabled), self.assertRaises(ValueError):
                require_fixture(good,enabled)

    @unittest.skipUnless(os.getenv('PLATFORM_TEST_POSTGRES_ROLLBACK_DSN'),
                         'Requires dedicated disposable PostgreSQL rollback fixture.')
    def test_audit_fault_preserves_rollout_and_retry_commits_once(self):
        import psycopg
        from psycopg.conninfo import conninfo_to_dict

        dsn = os.environ['PLATFORM_TEST_POSTGRES_ROLLBACK_DSN']
        require_fixture(conninfo_to_dict(dsn),os.getenv('GPUOPS_DISPOSABLE_POSTGRES_ROLLBACK_FIXTURE'))
        report = {'schema_version':1,'scope':'Disposable PostgreSQL rollback audit-write fault; not service recovery',
                  'passed':False,'checks':{}}
        try:
            # Refuse reuse before any application schema/state write.
            with psycopg.connect(dsn,autocommit=True,connect_timeout=3) as db:
                self.assertIsNone(db.execute("SELECT to_regclass('public.release_state')").fetchone()[0])
                self.assertEqual(db.execute('SELECT current_schema()').fetchone()[0],'public')
                self.assertEqual(db.execute("SELECT count(*) FROM pg_class AS c JOIN pg_namespace AS n "
                                            "ON n.oid = c.relnamespace WHERE n.nspname = 'public'").fetchone()[0],0)
                self.assertEqual(db.execute("SELECT count(*) FROM pg_proc AS p JOIN pg_namespace AS n "
                                            "ON n.oid = p.pronamespace WHERE n.nspname = 'public'").fetchone()[0],0)
                report['checks']['empty_target_before_initialization'] = True
                report['server_version_num'] = int(db.execute('SHOW server_version_num').fetchone()[0])
                self.assertTrue(db.execute('SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()').fetchone()[0])
                report['checks']['tls_connection'] = True
            revisions = {'stable':'first','candidate':'second','next':'third'}
            store = PostgresReleaseStore(dsn,'stable',revisions)
            OperationsStore(store)
            def approve(generation,revision):
                return store.record_validation(generation,actor='fixture-validator',detail={
                    'passed':True,'revision':revision,'policy':'fixture-policy',
                    'fingerprint':revisions[revision],'checked_at':int(time())})
            approve(0,'candidate')
            store.switch(1,action='promote',actor='fixture-promoter',revision='candidate',policy='fixture-policy',ttl=600)
            approve(2,'next')
            limits = CanaryPolicy(max_percent=25,minimum_samples=5)
            store.set_canary(3,actor='fixture-promoter',revision='next',percent=5,policy='fixture-policy',ttl=600,limits=limits)
            before, history = store.status(), store.history(0,20)
            self.assertEqual((before['generation'],before['active'],before['previous']),(4,'candidate','stable'))
            self.assertEqual(before['canary']['revision'],'next')
            self.assertEqual(before['approval']['revision'],'next')
            self.assertFalse(store.canary_status(limits)['evidence']['passed'])
            def rollback(expected=4,revision='stable'):
                return store.switch(expected,action='rollback',actor='fixture-promoter',revision=revision,
                                    policy='fixture-policy',ttl=600,limits=limits)
            with self.assertRaisesRegex(ReleaseConflict,'rollback_target_unavailable'):
                rollback(revision='next')
            self.assertEqual(store.status(),before)
            self.assertEqual(store.history(0,20),history)
            report['checks']['wrong_target_preserves_state_and_history'] = True
            def drop_fault():
                with store.write() as db:
                    db.execute('DROP TRIGGER IF EXISTS fixture_reject_rollback ON release_events')
                    db.execute('DROP FUNCTION IF EXISTS fixture_reject_rollback()')
            with store.write() as db:
                db.execute("""CREATE FUNCTION fixture_reject_rollback() RETURNS trigger LANGUAGE plpgsql AS $$
                              BEGIN RAISE EXCEPTION 'fixture rollback audit failure'; END; $$""")
                db.execute("""CREATE TRIGGER fixture_reject_rollback BEFORE INSERT ON release_events
                              FOR EACH ROW WHEN (NEW.action = 'rollback')
                              EXECUTE FUNCTION fixture_reject_rollback()""")
            self.addCleanup(drop_fault)
            with self.assertRaises(SharedStateUnavailable) as raised:
                rollback()
            self.assertIsInstance(raised.exception.__cause__,psycopg.errors.RaiseException)
            self.assertEqual(raised.exception.__cause__.sqlstate,'P0001')
            report['fault'] = {'application_exception':'SharedStateUnavailable','driver_sqlstate':'P0001'}
            reopened = PostgresReleaseStore(dsn,'stable',revisions)
            self.assertEqual(reopened.status(),before)
            self.assertEqual(reopened.history(0,20),history)
            report['checks']['audit_fault_preserves_full_state_and_history_after_reopen'] = True
            drop_fault()
            restored = rollback()
            self.assertEqual(restored,dict(generation=5,active='stable',previous=None,approval=None,canary=None))
            final = PostgresReleaseStore(dsn,'stable',revisions)
            self.assertEqual(final.status(),restored)
            events = final.history(0,20)
            self.assertEqual([event['action'] for event in events],['validate','promote','validate','canary_set','rollback'])
            self.assertEqual(events[-1]['revision'],'stable')
            self.assertEqual(events[-1]['detail'],{'from':'candidate'})
            report['checks']['retry_persists_intended_revision_and_one_rollback_event'] = True
            with self.assertRaisesRegex(ReleaseConflict,'generation_conflict'):
                rollback()
            self.assertEqual(final.status(),restored)
            self.assertEqual(final.history(0,20),events)
            report['checks']['stale_retry_preserves_state_and_history'] = True
            report['final_state'] = restored
            report['passed'] = True
        except Exception as error:
            report['error_type'] = type(error).__name__
            raise
        finally:
            # Synthetic aggregates only; never print connection settings or database payloads.
            print(json.dumps(report,sort_keys=True))


if __name__ == '__main__':
    unittest.main()
