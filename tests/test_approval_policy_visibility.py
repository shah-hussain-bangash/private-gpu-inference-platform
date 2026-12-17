"""Ownership visibility with synthetic backends and owned SQLite state only."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.process_approval import ProcessApproval
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration, OPS_HEADERS


class ApprovalSummaryTests(unittest.TestCase):
    def test_persistent_scope_does_not_claim_process_ownership(self):
        result = ProcessApproval(False).summary({'revision': 'candidate'}, {'revision': 'candidate'})
        self.assertEqual(result['scope'], 'persistent-evidence')
        self.assertIsNone(result['owner_matches'])
        self.assertFalse(result['requires_revalidation'])
        self.assertFalse(result['candidate_routing_paused_by_owner'])

    def test_current_process_summary_matches_receipt_without_exporting_owner(self):
        owner = ProcessApproval(True)
        result = owner.summary(owner.stamp({'passed': True}))
        self.assertTrue(result['owner_matches'])
        self.assertFalse(result['requires_revalidation'])
        self.assertEqual(set(result), {'scope', 'approval_present', 'owner_matches', 'process_rebuild_required',
                                       'requires_revalidation', 'candidate_routing_paused_by_owner'})
        self.assertNotIn(owner.session, json.dumps(result))

    def test_new_gateway_reports_foreign_stored_canary_as_held(self):
        old, fresh = ProcessApproval(True), ProcessApproval(True)
        result = fresh.summary(old.stamp({'revision': 'candidate'}), {'revision': 'candidate'})
        self.assertTrue(result['approval_present'])
        self.assertFalse(result['owner_matches'])
        self.assertTrue(result['requires_revalidation'])
        self.assertTrue(result['candidate_routing_paused_by_owner'])

    def test_missing_approval_is_not_a_foreign_approval(self):
        result = ProcessApproval(True).summary(None)
        self.assertFalse(result['approval_present'])
        self.assertFalse(result['requires_revalidation'])
        self.assertFalse(result['candidate_routing_paused_by_owner'])

    def test_inherited_process_context_reports_rebuild_without_pid_export(self):
        owner = ProcessApproval(True)
        approval = owner.stamp({'revision': 'candidate'})
        with patch('platform_local.process_approval.os.getpid', return_value=owner.creator_pid + 1):
            result = owner.summary(approval, {'revision': 'candidate'})
        self.assertTrue(result['process_rebuild_required'])
        self.assertFalse(result['owner_matches'])
        self.assertTrue(result['candidate_routing_paused_by_owner'])
        self.assertFalse(any('pid' in key or 'session' in key for key in result))


class ApprovalPolicyVisibilityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory(); self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'owned.sqlite'

    def app(self, scope):
        return build_managed_gateway(configuration(approval_scope=scope, canary={'max_percent': 10}),
                                     self.path, LocalIdentity('app-test', 'operator-test'),
                                     backend_factory=lambda spec: FixtureRevision(spec.name))

    def client(self, app):
        client = httpx.AsyncClient(base_url='https://test', headers=OPS_HEADERS,
                                  transport=httpx.ASGITransport(app=app))
        self.addAsyncCleanup(client.aclose)
        return client

    async def test_default_mode_stays_compatible_and_handover_explains_scope(self):
        app = self.app('persistent-evidence'); client = self.client(app)
        before = app.state.release_store.status()
        release = (await client.get('/internal/releases')).raise_for_status().json()
        self.assertNotIn('approval_scope', release)
        overview = (await client.get('/internal/operations/overview')).raise_for_status().json()
        handover = (await client.get('/internal/operations/handover')).raise_for_status().json()
        self.assertEqual(overview['approval_policy'], handover['approval_policy'])
        self.assertEqual(overview['approval_policy']['scope'], 'persistent-evidence')
        self.assertIsNone(overview['approval_policy']['owner_matches'])
        self.assertEqual(app.state.release_store.status(), before)

    async def test_reopened_gateway_overview_and_handover_report_stored_canary_hold(self):
        first = self.app('gateway-process'); client = self.client(first)
        response = await client.post('/internal/releases/validate', headers={'X-Release-Generation': '0'},
                                     json={'revision': 'candidate'})
        response.raise_for_status()
        generation = first.state.release_store.status()['generation']
        response = await client.post('/internal/releases/canary', headers={'X-Release-Generation': str(generation)},
                                     json={'revision': 'candidate', 'percent': 5})
        response.raise_for_status()
        current = (await client.get('/internal/operations/overview')).raise_for_status().json()
        self.assertTrue(current['approval_policy']['owner_matches'])
        # Reconstruct only the owned test app. No worker/service process is restarted.
        second = self.app('gateway-process'); reopened = self.client(second)
        before = second.state.release_store.status()
        history = second.state.release_store.recent_history(10)
        status = (await reopened.get('/internal/releases')).raise_for_status().json()
        overview = (await reopened.get('/internal/operations/overview')).raise_for_status().json()
        handover = (await reopened.get('/internal/operations/handover')).raise_for_status().json()
        self.assertFalse(status['approval_owner_matches'])
        self.assertEqual(overview['approval_policy'], handover['approval_policy'])
        self.assertTrue(overview['approval_policy']['requires_revalidation'])
        self.assertTrue(overview['approval_policy']['candidate_routing_paused_by_owner'])
        self.assertEqual(overview['release']['active'], 'stable')
        self.assertEqual(overview['release']['canary']['revision'], 'candidate')
        self.assertEqual(second.state.release_store.status(), before)
        self.assertEqual(second.state.release_store.recent_history(10), history)

    async def test_policy_visibility_remains_reader_protected(self):
        app = self.app('gateway-process')
        async with httpx.AsyncClient(base_url='https://test', transport=httpx.ASGITransport(app=app)) as client:
            for path in ('/internal/operations/overview', '/internal/operations/handover'):
                self.assertEqual((await client.get(path)).status_code, 401)
                self.assertIn((await client.get(path, headers={'Authorization': 'Bearer app-test'})).status_code,
                              (401, 403))


if __name__ == '__main__':
    unittest.main()
