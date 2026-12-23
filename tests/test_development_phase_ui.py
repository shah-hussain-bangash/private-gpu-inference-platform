"""Read-only project planning, metadata privacy and API access; no model run."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import httpx

from platform_local.development_plan import development_plan, HELDOUT_SHA256
from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from rehearsal.dashboard_app import create_app
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration


class DevelopmentPlanTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(); self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'review.json'
        self.record = dict(schema_version=1, dataset_sha256=HELDOUT_SHA256, status='pending',
                           reviewed_pair_count=0, required_pair_count=30,
                           independent_reviewer=None, review_reference=None)
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.record))

    def test_all_remaining_phases_are_explicit_without_release_authority(self):
        plan = development_plan(self.path)
        self.assertEqual([p['id'] for p in plan['phases']], ['release-state', 'network', 'gpu-supervision',
                         'bilingual', 'application', 'deployment-recovery', 'cost'])
        self.assertEqual((plan['authority'], plan['release_status'], plan['final_evaluation']),
                         ('none', 'blocked', 'paused'))
        self.assertEqual(plan['review'], dict(status='pending', reviewed_pairs=0, required_pairs=30))
        self.assertEqual(sum(p['local'] for p in plan['phases']), 4)
        for phase in plan['phases']:
            self.assertTrue(phase['remaining'] and phase['next_step'] and phase['prerequisite'])
            self.assertTrue(phase['evidence_url'].startswith('https://github.com/'))

    def test_mutating_a_response_does_not_change_the_shared_plan(self):
        result = development_plan(self.path); result['phases'][0]['status'] = 'complete'
        self.assertEqual(development_plan(self.path)['phases'][0]['status'], 'Engineering remains')

    def test_missing_malformed_or_oversized_metadata_is_unavailable(self):
        for content in (b'PRIVATE malformed', b'{}', b'x' * 8193):
            self.path.write_bytes(content)
            result = development_plan(self.path)
            self.assertEqual(result['review']['status'], 'unavailable')
            self.assertIsNone(result['review']['reviewed_pairs'])
            self.assertNotIn('PRIVATE', json.dumps(result))
        self.path.unlink()
        self.assertEqual(development_plan(self.path)['review']['status'], 'unavailable')

    def test_invalid_count_or_corpus_binding_is_not_presented_as_review_progress(self):
        for updates in ({'reviewed_pair_count': True}, {'reviewed_pair_count': 31},
                        {'required_pair_count': 29}, {'dataset_sha256': 'f' * 64}, {'status': 'complete'}):
            original = deepcopy(self.record); self.record.update(updates); self.save()
            with self.subTest(updates=updates):
                self.assertEqual(development_plan(self.path)['review']['status'], 'unavailable')
            self.record = original

    def test_recorded_review_does_not_resume_evaluation_or_publish_reviewer_fields(self):
        self.record.update(status='approved', reviewed_pair_count=30, independent_reviewer='PRIVATE-NAME',
                           review_reference='PRIVATE-REFERENCE')
        self.save(); plan = development_plan(self.path)
        self.assertEqual(plan['review']['reviewed_pairs'], 30)
        self.assertEqual(plan['review']['status'], 'approved')
        self.assertEqual(next(p for p in plan['phases'] if p['id'] == 'bilingual')['status'], 'Final evaluation pending')
        self.assertEqual(plan['final_evaluation'], 'paused')
        self.assertEqual(plan['release_status'], 'blocked')
        self.assertNotIn('PRIVATE', json.dumps(plan))
        self.record['review_reference'] = None; self.save()
        self.assertEqual(development_plan(self.path)['review']['status'], 'unavailable')

    async def test_portal_and_console_use_the_same_safe_catalog(self):
        app = create_app(operations_console='/ops/operations/')
        async with httpx.AsyncClient(base_url='https://test', transport=httpx.ASGITransport(app=app)) as client:
            response = await client.get('/demo/development-plan'); response.raise_for_status()
            plan = response.json(); self.assertEqual(plan['phases'], development_plan()['phases'])
            self.assertEqual(plan['operations_console'], '/ops/operations/')
            self.assertEqual((await client.post('/demo/development-plan')).status_code, 405)
            script = await client.get('/development-plan.js')
            self.assertEqual(script.status_code, 200)
            self.assertIn('renderDevelopmentPlan', script.text)

    async def test_console_requires_reader_access_and_exposes_no_write_action(self):
        app = build_managed_gateway(configuration(), Path(self.directory.name) / 'owned.sqlite',
                                    LocalIdentity('app-test', 'operator-test'),
                                    backend_factory=lambda spec: FixtureRevision(spec.name))
        auth = {'Authorization': 'Bearer operator-test'}
        async with httpx.AsyncClient(base_url='https://test', transport=httpx.ASGITransport(app=app)) as client:
            before = (await client.get('/internal/releases', headers=auth)).json()
            self.assertEqual((await client.get('/internal/operations/development-plan')).status_code, 401)
            self.assertIn((await client.get('/internal/operations/development-plan',
                headers={'Authorization': 'Bearer app-test'})).status_code, (401, 403))
            response = await client.get('/internal/operations/development-plan', headers=auth)
            response.raise_for_status()
            self.assertEqual(response.headers['cache-control'], 'no-store')
            self.assertEqual(response.json()['phases'], development_plan()['phases'])
            self.assertEqual((await client.post('/internal/operations/development-plan', headers=auth)).status_code, 405)
            after = (await client.get('/internal/releases', headers=auth)).json()
        self.assertEqual(before, after)

    async def test_separate_operations_reader_can_view_plan(self):
        async def reader(request, role):
            return 'reader' if role == 'operations' else None
        app = build_managed_gateway(configuration(separate_operator_roles=True),
                                    Path(self.directory.name) / 'reader.sqlite', reader,
                                    backend_factory=lambda spec: FixtureRevision(spec.name))
        async with httpx.AsyncClient(base_url='https://test', transport=httpx.ASGITransport(app=app)) as client:
            response = await client.get('/internal/operations/development-plan')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['authority'], 'none')


if __name__ == '__main__':
    unittest.main()
