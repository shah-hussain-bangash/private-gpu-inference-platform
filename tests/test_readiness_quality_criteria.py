"""Operator criteria cannot be weakened by self-selected report thresholds; fixtures only."""

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
import io
import unittest
from unittest.mock import patch

from rehearsal.production_review import build, main
import test_production_readiness as compiler_fixture


class ReadinessQualityCriteriaTests(unittest.TestCase):
    def setUp(self):
        self.fixture = compiler_fixture.EvidenceCompilerTests('test_empty_and_valid_expected_tracks')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.args = self.fixture.args
        self.args.minimum_english = '1'
        self.args.minimum_arabic = '1'
        self.session, self.quality = self.fixture.hardware_and_quality()

    def save(self):
        self.fixture.save('private_session', self.session)
        self.fixture.save('private_quality', self.quality)

    @staticmethod
    def wrong(report, language):
        next(row for row in report['cases'] if row['language'] == language)['exact_match'] = False
        report['by_language'][language]['matched'] -= 1

    def test_weak_report_threshold_cannot_pass_strict_operator_policy(self):
        self.quality['min_exact_match_each_language'] = '.1'
        self.wrong(self.quality, 'ar')
        self.save()
        self.assertEqual(build(self.args).checks['Bilingual model quality'].status, 'failed')

    def test_english_and_arabic_operator_floors_are_independent(self):
        original = deepcopy(self.quality)
        self.args.minimum_english, self.args.minimum_arabic = '1', '.9'
        for language, expected in (('ar', 'passed'), ('en', 'failed')):
            with self.subTest(language=language):
                self.quality = deepcopy(original)
                self.quality['min_exact_match_each_language'] = '.1'
                self.wrong(self.quality, language)
                self.save()
                self.assertEqual(build(self.args).checks['Bilingual model quality'].status, expected)

    def test_stricter_report_policy_is_preserved(self):
        self.args.minimum_english = self.args.minimum_arabic = '.1'
        self.quality['min_exact_match_each_language'] = '1'
        self.wrong(self.quality, 'ar')
        self.save()
        self.assertEqual(build(self.args).checks['Bilingual model quality'].status, 'failed')

    def test_measured_quality_requires_both_operator_minima(self):
        self.save()
        for key in ('minimum_english', 'minimum_arabic'):
            with self.subTest(key=key):
                setattr(self.args, key, None)
                with self.assertRaises(ValueError):
                    build(self.args)
                setattr(self.args, key, '1')

    def test_invalid_operator_criteria_are_rejected(self):
        self.save()
        for key in ('minimum_english', 'minimum_arabic'):
            for value in (True, 'NaN', 'Infinity', '0', '-.1', '1.01'):
                with self.subTest(key=key, value=value):
                    setattr(self.args, key, value)
                    with self.assertRaises(ValueError):
                        build(self.args)
            setattr(self.args, key, '1')

    def test_managed_side_cannot_use_a_weaker_threshold(self):
        self.quality['min_exact_match_each_language'] = '.1'
        self.save()
        managed = deepcopy(self.quality)
        managed['declared_capture_id'] = 'b' * 32
        self.wrong(managed, 'ar')
        self.fixture.save('managed_session', {**self.session, 'capture_id': 'b' * 32,
                                            'provenance': 'operator-declared-managed'})
        self.fixture.save('managed_quality', managed)
        check = build(self.args).checks['Matched hosting comparison']
        self.assertEqual(check.status, 'failed')
        self.assertIn('managed minima EN 1, AR 1', check.detail)

    def test_quality_digest_and_detail_bind_operator_criteria(self):
        self.quality['min_exact_match_each_language'] = '.1'
        self.save()
        self.args.minimum_english = '.9'
        before = build(self.args).checks['Bilingual model quality']
        self.args.minimum_english = '1'
        after = build(self.args).checks['Bilingual model quality']
        self.assertNotEqual(before.sha256, after.sha256)
        self.assertIn('min 0.9', before.detail)
        self.assertIn('min 1', after.detail)

    def test_low_minima_do_not_allow_incomplete_requests(self):
        self.args.minimum_english = self.args.minimum_arabic = '.1'
        self.quality['min_exact_match_each_language'] = '.1'
        self.wrong(self.quality, 'ar')
        row = next(row for row in self.quality['cases'] if row['language'] == 'ar')
        row['outcome'] = 'client_timeout'
        self.quality['by_language']['ar']['completed'] -= 1
        self.save()
        self.assertEqual(build(self.args).checks['Bilingual model quality'].status, 'failed')

    def test_pending_only_review_does_not_require_quality_criteria(self):
        self.args.minimum_english = self.args.minimum_arabic = None
        self.assertEqual(set(build(self.args).summary().values()), {'pending'})

    def test_cli_accepts_explicit_criteria_and_refuses_missing_ones(self):
        self.save()
        command = ['production_review', '--revision', self.args.revision,
                   '--deployment', self.args.deployment, '--private-session', str(self.args.private_session),
                   '--private-quality', str(self.args.private_quality)]
        with patch('sys.argv', command), redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)
        with patch('sys.argv', command + ['--minimum-english', '1', '--minimum-arabic', '1']), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(main(), 0)


if __name__ == '__main__':
    unittest.main()
