import sqlite3
from contextlib import closing
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import time

import httpx
from starlette.requests import Request

from platform_local.platform_auth import IdentityUnavailable, IntrospectionIdentity
from platform_local.release_store import ReleaseConflict, ReleaseStore


class ReleaseStoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "releases.sqlite"
        self.revisions = {"stable": "first", "candidate": "second"}
        self.store = ReleaseStore(self.path, "stable", self.revisions)

    def approve(self, checked_at=None):
        self.store.record_validation(0, actor="operator", detail={
            "passed": True, "revision": "candidate", "policy": "v1", "fingerprint": "second",
            "checked_at": int(time()) if checked_at is None else checked_at,
        })

    def promote(self, policy="v1"):
        return self.store.switch(
            1, action="promote", revision="candidate", actor="operator", policy=policy, ttl=600,
        )

    def test_two_promotions_cannot_commit_at_the_same_generation(self):
        self.approve()

        def attempt():
            try:
                self.promote()
                return "promoted"
            except ReleaseConflict as error:
                return str(error)

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(lambda _: attempt(), range(2)), ["promoted", "generation_conflict"])
        reopened = ReleaseStore(self.path, "stable", self.revisions)
        self.assertEqual(reopened.status()["active"], "candidate")
        self.assertEqual([row["action"] for row in reopened.history(0, 10)], ["validate", "promote"])

    def test_expired_approval_does_not_change_state(self):
        self.approve(int(time()) - 1000)
        with self.assertRaisesRegex(ReleaseConflict, "candidate_requires_validation"):
            self.promote()
        self.assertEqual(self.store.status()["generation"], 1)

    def test_revalidation_start_revokes_atomically_and_survives_reopen(self):
        self.approve()
        before = self.store.status()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER refuse_start BEFORE INSERT ON release_events "
                       "WHEN NEW.action = 'validate_start' BEGIN SELECT RAISE(ABORT, 'audit failed'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.begin_validation(1, actor='validator', revision='candidate')
        self.assertEqual(self.store.status(), before)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DROP TRIGGER refuse_start')
        started = self.store.begin_validation(1, actor='validator', revision='candidate')
        self.assertEqual(started['generation'], 2)
        reopened = ReleaseStore(self.path, 'stable', self.revisions)
        self.assertIsNone(reopened.status()['approval'])
        self.assertEqual([row['action'] for row in reopened.history(0, 10)], ['validate','validate_start'])

    def test_first_validation_does_not_add_an_extra_generation(self):
        started = self.store.begin_validation(0, actor='validator', revision='candidate')
        self.assertEqual(started['generation'], 0)
        self.assertEqual(self.store.history(0, 10), [])

    def test_revalidation_start_and_promotion_have_only_one_winner(self):
        self.approve()
        def attempt(action):
            try:
                if action == 'start':
                    self.store.begin_validation(1, actor='validator', revision='candidate')
                else:
                    self.promote()
                return action
            except ReleaseConflict:
                return 'conflict'
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, ('start','promote')))
        self.assertEqual(results.count('conflict'), 1)
        self.assertEqual(self.store.status()['generation'], 2)
        self.assertEqual(len(self.store.history(0, 10)), 2)

    def test_policy_change_requires_revalidation(self):
        self.approve()
        with self.assertRaisesRegex(ReleaseConflict, "candidate_requires_validation"):
            self.promote(policy="v2")
        self.assertEqual(self.store.status()["active"], "stable")

    def test_event_failure_rolls_back_the_state_change(self):
        self.approve()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER refuse_event BEFORE INSERT ON release_events "
                       "BEGIN SELECT RAISE(ABORT, 'audit failed'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.promote()
        self.assertEqual(self.store.status()["active"], "stable")
        self.assertEqual(self.store.status()["generation"], 1)

    def test_revision_identity_cannot_be_rebound(self):
        with self.assertRaisesRegex(ValueError, "changed identity"):
            ReleaseStore(self.path, "stable", {**self.revisions, "candidate": "other"})
        self.assertEqual(ReleaseStore(self.path, "stable", self.revisions).status()["generation"], 0)


class IntrospectionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.request = Request({"type": "http", "headers": [(b"authorization", b"Bearer test-token")]})
        self.claims = {"active": True, "aud": ["platform"], "iss": "issuer", "sub": "app-id", "scope": "infer"}

    def identity(self, handler):
        return IntrospectionIdentity(
            endpoint="https://identity.invalid/introspect", issuer="issuer", audience="platform",
            client_id="gateway", client_secret="disposable-test-secret",
            scopes={"inference": "infer", "release": "operate"}, transport=httpx.MockTransport(handler),
        )

    async def test_scope_and_issuer_audience_are_enforced(self):
        def handler(request):
            self.assertEqual(request.method, "POST")
            self.assertIn(b"token=test-token", request.content)
            self.assertTrue(request.headers["Authorization"].startswith("Basic "))
            return httpx.Response(200, json=self.claims)

        identity = self.identity(handler)
        self.assertEqual(await identity(self.request, "inference"), "app-id")
        self.assertIsNone(await identity(self.request, "release"))
        for key, value in (("aud", ["different"]), ("iss", "different"), ("active", False)):
            with self.subTest(key=key):
                claims = self.claims.copy()
                self.claims[key] = value
                self.assertIsNone(await identity(self.request, "inference"))
                self.claims = claims

    async def test_unavailable_or_unbounded_identity_response_is_rejected(self):
        for response in (httpx.Response(503), httpx.Response(200, content=b"x" * 16385)):
            with self.subTest(status=response.status_code):
                identity = self.identity(lambda _: response)
                with self.assertRaises(IdentityUnavailable):
                    await identity(self.request, "inference")
