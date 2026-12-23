"""Disposable SQLite audit-write fault during rollback; no running service state."""

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from time import time
import unittest

from platform_local.canary import CanaryPolicy
from platform_local.operations_store import OperationsStore
from platform_local.release_store import ReleaseConflict, ReleaseStore


class RollbackAtomicityTests(unittest.TestCase):
    def test_failed_audit_preserves_canary_then_retry_restores_previous_revision(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'rollback.sqlite'
            revisions = {'stable':'first','candidate':'second','next':'third'}
            store = ReleaseStore(path,'stable',revisions)
            OperationsStore(store)
            def approve(generation, revision):
                return store.record_validation(generation,actor='fixture-validator',detail={
                    'passed':True,'revision':revision,'policy':'fixture-policy',
                    'fingerprint':revisions[revision],'checked_at':int(time())})
            approve(0,'candidate')
            store.switch(1,action='promote',actor='fixture-promoter',revision='candidate',
                         policy='fixture-policy',ttl=600)
            approve(2,'next')
            limits = CanaryPolicy(max_percent=25,minimum_samples=5)
            store.set_canary(3,actor='fixture-promoter',revision='next',percent=5,
                             policy='fixture-policy',ttl=600,limits=limits)
            before = store.status()
            history = store.history(0,20)
            self.assertEqual((before['active'],before['previous']),('candidate','stable'))
            self.assertEqual(before['canary']['revision'],'next')
            self.assertEqual(before['approval']['revision'],'next')
            self.assertFalse(store.canary_status(limits)['evidence']['passed'])
            def rollback(expected=4, revision='stable'):
                return store.switch(expected,action='rollback',actor='fixture-promoter',
                                    revision=revision,policy='fixture-policy',ttl=600,limits=limits)
            # A target outside the recorded previous revision cannot clear this rollout.
            with self.assertRaisesRegex(ReleaseConflict,'rollback_target_unavailable'):
                rollback(revision='next')
            self.assertEqual(store.status(),before)
            self.assertEqual(store.history(0,20),history)
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("CREATE TRIGGER refuse_rollback BEFORE INSERT ON release_events "
                           "WHEN NEW.action = 'rollback' BEGIN SELECT RAISE(ABORT, 'fixture audit failure'); END")
            with self.assertRaisesRegex(sqlite3.IntegrityError,'fixture audit failure'):
                rollback()
            # Reopen through a separate store instance to observe committed data.
            reopened = ReleaseStore(path,'stable',revisions)
            self.assertEqual(reopened.status(),before)
            self.assertEqual(reopened.history(0,20),history)
            with closing(sqlite3.connect(path)) as db,db:
                db.execute('DROP TRIGGER refuse_rollback')
            restored = rollback()
            self.assertEqual(restored,dict(generation=5,active='stable',previous=None,
                                           approval=None,canary=None))
            final = ReleaseStore(path,'stable',revisions)
            self.assertEqual(final.status(),restored)
            events = final.history(0,20)
            self.assertEqual([event['action'] for event in events],
                             ['validate','promote','validate','canary_set','rollback'])
            self.assertEqual(events[-1]['revision'],'stable')
            self.assertEqual(events[-1]['detail'],{'from':'candidate'})
            with self.assertRaisesRegex(ReleaseConflict,'generation_conflict'):
                rollback()
            self.assertEqual(final.status(),restored)
            self.assertEqual(final.history(0,20),events)


if __name__ == '__main__':
    unittest.main()
