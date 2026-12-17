"""Advisory GPU/quality metadata is authored; no GPU, model or held-out request."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import httpx

from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.staging_reports import ReportIntake, compile_reports
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration
import test_production_readiness as fixture


class GPUIntakeCriteriaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.fixture = fixture.EvidenceCompilerTests('test_empty_and_valid_expected_tracks')
        self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.session, self.quality = self.fixture.hardware_and_quality()

    def intake(self, criteria=None, *, kind='gpu', reports=None):
        return ReportIntake(git_revision='a'*40, deployment='gpu-staging', kind=kind, base_review=None,
            reports=reports or [self.session, self.quality], quality_criteria=criteria)

    def criteria(self, **changes):
        return dict(minimum_english='1', minimum_arabic='1', **changes)

    def wrong(self, language, category=None):
        next(row for row in self.quality['cases'] if row['language'] == language
             and (category is None or row['category'] == category))['exact_match'] = False
        self.quality['by_language'][language]['matched'] -= 1

    def test_explicit_quality_policy_restores_valid_advisory_import(self):
        result = compile_reports(self.intake(self.criteria()))
        self.assertEqual(result['Bilingual model quality'].status, 'passed')
        self.assertIn('min 1', result['Bilingual model quality'].detail)

    def test_missing_operator_policy_is_not_inferred_from_report(self):
        with self.assertRaises(ValueError):
            self.intake()

    def test_quality_policy_is_rejected_for_unrelated_report_types(self):
        with self.assertRaises(ValueError):
            self.intake(self.criteria(), kind='restore', reports=[{}])

    def test_invalid_or_nonstring_language_criteria_are_refused(self):
        for value in (True, 1, .9, '0', '-.1', 'NaN', 'Infinity', '1.01', ''):
            criteria = self.criteria(); criteria['minimum_arabic'] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.intake(criteria)

    def test_english_and_arabic_floors_remain_independent(self):
        original = deepcopy(self.quality)
        for language, expected in (('ar', 'passed'), ('en', 'failed')):
            self.quality = deepcopy(original); self.quality['min_exact_match_each_language'] = '.1'
            self.wrong(language)
            with self.subTest(language=language):
                result = compile_reports(self.intake(dict(minimum_english='1', minimum_arabic='.9')))
                self.assertEqual(result['Bilingual model quality'].status, expected)

    def test_stricter_report_floor_is_not_weakened_by_operator_input(self):
        self.quality['min_exact_match_each_language'] = '1'; self.wrong('ar')
        result = compile_reports(self.intake(dict(minimum_english='.9', minimum_arabic='.9')))
        self.assertEqual(result['Bilingual model quality'].status, 'failed')

    def test_citation_and_abstention_policy_is_forwarded(self):
        original = deepcopy(self.quality)
        for category in ('citation', 'abstention'):
            self.quality = deepcopy(original); self.quality['min_exact_match_each_language'] = '.1'
            self.wrong('ar', category)
            criteria = dict(minimum_english='.9', minimum_arabic='.9', **{'minimum_'+category: '1'})
            with self.subTest(category=category):
                result = compile_reports(self.intake(criteria))
                self.assertEqual(result['Bilingual model quality'].status, 'failed')
        with self.assertRaises(ValueError):
            self.intake(self.criteria(minimum_citation='NaN'))

    def test_policy_digest_retains_high_precision_criteria(self):
        first = compile_reports(self.intake(dict(minimum_english='.9', minimum_arabic='.9')))
        precise = '.90000000000000000000000000001'
        second = compile_reports(self.intake(dict(minimum_english=precise, minimum_arabic='.9')))
        self.assertNotEqual(first['Bilingual model quality'].sha256, second['Bilingual model quality'].sha256)

    def test_declared_fixture_sources_remain_refused(self):
        self.session['provenance'] = 'protocol-fixture-no-gpu'
        with self.assertRaises(ValueError):
            compile_reports(self.intake(self.criteria()))

    def test_linked_capture_identity_is_still_required(self):
        self.quality['declared_capture_id'] = 'b'*32
        with self.assertRaises(ValueError):
            compile_reports(self.intake(self.criteria()))

    async def test_api_requires_policy_and_records_failed_quality_without_switching_release(self):
        self.quality['min_exact_match_each_language'] = '.1'; self.wrong('ar')
        payload = dict(git_revision='a'*40, deployment='gpu-staging', kind='gpu', base_review=None,
                       reports=[self.session, self.quality])
        with tempfile.TemporaryDirectory() as directory:
            app = build_managed_gateway(configuration(), Path(directory)/'owned.sqlite',
                LocalIdentity('app-test', 'operator-test'), backend_factory=lambda spec: FixtureRevision(spec.name))
            auth = {'Authorization': 'Bearer operator-test'}
            async with httpx.AsyncClient(base_url='https://test', transport=httpx.ASGITransport(app=app)) as client:
                before = (await client.get('/internal/releases', headers=auth)).raise_for_status().json()
                missing = await client.post('/internal/operations/production-review/intake', headers=auth, json=payload)
                self.assertEqual(missing.status_code, 422)
                payload['quality_criteria'] = self.criteria(minimum_citation='1', minimum_abstention='1')
                saved = await client.post('/internal/operations/production-review/intake', headers=auth, json=payload)
                saved.raise_for_status()
                current = (await client.get('/internal/operations/production-review', headers=auth)).raise_for_status().json()
                after = (await client.get('/internal/releases', headers=auth)).raise_for_status().json()
        self.assertEqual(current['latest']['report']['checks']['Bilingual model quality']['status'], 'failed')
        self.assertEqual((before['active'], before['generation']), (after['active'], after['generation']))


if __name__ == '__main__':
    unittest.main()
