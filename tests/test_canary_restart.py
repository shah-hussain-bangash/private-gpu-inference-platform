"""Disposable SQLite restart controls; no existing gateway/database is opened."""

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from time import time
import unittest

from platform_local.canary import CanaryPolicy
from platform_local.operations_store import OperationsStore
from platform_local.release_store import ReleaseStore


class CanaryRestartTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'fixture.sqlite'
        self.revisions={'stable':'first','candidate':'second'}
        self.store=ReleaseStore(self.path,'stable',self.revisions)
        OperationsStore(self.store)
        self.limits=CanaryPolicy(max_percent=25,minimum_samples=5)
        self.store.record_validation(0,actor='fixture',detail={
            'passed':True,'revision':'candidate','policy':'fixture-policy','fingerprint':'second','checked_at':int(time())})
        self.store.set_canary(1,actor='fixture',revision='candidate',percent=5,policy='fixture-policy',ttl=600,limits=self.limits)

    def assert_missing_refused_without_mutation(self):
        state=self.store.status();history=self.store.history(0,20)
        with closing(sqlite3.connect(self.path)) as db:
            inventory=db.execute('SELECT name, fingerprint FROM revisions ORDER BY name').fetchall()
        with self.assertRaisesRegex(ValueError,'Keep the canary revision configured'):
            ReleaseStore(self.path,'stable',{'stable':'first','new-unused':'third'})
        self.assertEqual(self.store.status(),state)
        self.assertEqual(self.store.history(0,20),history)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT name, fingerprint FROM revisions ORDER BY name').fetchall(),inventory)

    def test_missing_live_canary_refuses_restart_atomically(self):
        self.assertGreater(self.store.status()['canary']['expires_at'],time())
        self.assert_missing_refused_without_mutation()

    def test_expired_canary_still_requires_explicit_state_transition(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('UPDATE release_canary SET expires_at = 0')
        self.assert_missing_refused_without_mutation()

    def test_configured_restart_preserves_rollout_and_identity(self):
        before=self.store.status();history=self.store.history(0,20)
        reopened=ReleaseStore(self.path,'stable',self.revisions)
        self.assertEqual(reopened.status(),before)
        self.assertEqual(reopened.history(0,20),history)
        with self.assertRaisesRegex(ValueError,'changed identity'):
            ReleaseStore(self.path,'stable',{'stable':'first','candidate':'different'})
        self.assertEqual(self.store.status(),before)

    def test_explicit_stop_allows_removal_and_preserves_audit(self):
        stopped=self.store.stop_canary(2,actor='fixture',reason='operator_stop',limits=self.limits)
        reopened=ReleaseStore(self.path,'stable',{'stable':'first'})
        self.assertEqual(reopened.status(),stopped)
        self.assertEqual(stopped['generation'],3)
        self.assertIsNone(stopped['canary'])
        self.assertIsNone(stopped['approval'])
        self.assertEqual([row['action'] for row in reopened.history(0,20)],['validate','canary_set','canary_stop'])


if __name__ == '__main__':
    unittest.main()
