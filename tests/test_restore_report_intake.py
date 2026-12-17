"""Authored report claims and an owned SQLite/ASGI dashboard; no real restore/staging."""
from pathlib import Path
import tempfile
import unittest

import httpx

from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from platform_local.production_evidence import TABLES
from platform_local.staging_reports import ReportIntake, compile_reports, digest
from rehearsal.operations_demo import FixtureRevision
from rehearsal.shared_recovery import manifest_digest
from test_operations_platform import configuration

FLAGS = ('separate_target', 'target_initially_empty', 'restore_completed', 'source_checkpoints_match',
         'content_verified', 'archive_link_created', 'archive_published')


def report():
    tables = {name: dict(rows=1, sha256='a'*64) for name in TABLES}
    sequences = {'authored_seq': dict(sha256='b'*64)}
    release = dict(generation=7, active='candidate', previous='stable')
    fingerprint = manifest_digest(dict(tables=tables, sequences=sequences, release_state=release))
    return dict(schema_version=2, status='verified', git_revision='a'*40, deployment='test-stage',
        environment='operator-approved-staging',
        scope='bounded public-table content and sequence-state restore; quiescent source required',
        max_rows_per_table=10, max_relations=64, checks=dict.fromkeys(FLAGS, True),
        source_manifest_sha256=fingerprint, restored_manifest_sha256=fingerprint,
        table_manifests=tables, sequence_manifests=sequences, release_state=release,
        restored=dict(generation=7, **dict.fromkeys(TABLES, 1)), archive_sha256='c'*64, archive_bytes=1234,
        restore_seconds=.1, target_seconds=1, lost_commits=0, max_lost_commits=0)


def intake(source):
    return ReportIntake(git_revision='a'*40, deployment='test-stage', kind='restore',
                        base_review=None, reports=[source])


class RestoreReportIntakeTests(unittest.IsolatedAsyncioTestCase):
    def test_valid_consistent_authored_report_remains_recordable(self):
        source = report(); result = compile_reports(intake(source))
        self.assertEqual({row.status for row in result.values()}, {'passed'})
        self.assertEqual({row.sha256 for row in result.values()}, {digest(source)})

    def test_failed_status_cannot_pass_from_one_restored_state_row(self):
        source = report(); source['status'] = 'failed'
        result = compile_reports(intake(source))
        self.assertEqual({row.status for row in result.values()}, {'failed'})

    def test_each_failed_checkpoint_blocks_both_checks(self):
        for flag in FLAGS:
            source = report(); source['checks'][flag] = False
            with self.subTest(flag=flag):
                result = compile_reports(intake(source))
                self.assertEqual({row.status for row in result.values()}, {'failed'})

    def test_failed_partial_report_needs_no_invented_archive_or_loss_values(self):
        source = report(); source['status'] = 'failed'; source['checks'] = dict.fromkeys(FLAGS, False)
        for key in ('archive_sha256', 'archive_bytes', 'restored', 'restore_seconds', 'target_seconds',
                    'lost_commits', 'max_lost_commits', 'table_manifests', 'sequence_manifests', 'release_state'):
            del source[key]
        result = compile_reports(intake(source))
        self.assertEqual({row.status for row in result.values()}, {'failed'})

    def test_legacy_count_only_report_is_invalid(self):
        source = report()
        for key in ('schema_version', 'checks', 'status', 'table_manifests', 'sequence_manifests'):
            del source[key]
        with self.assertRaises(ValueError):
            compile_reports(intake(source))

    def test_report_version_status_and_checkpoint_flags_have_strict_types(self):
        for change in ({'schema_version': 2.0}, {'status': True}, {'checks': {}},
                       {'checks': dict.fromkeys(FLAGS, 1)}):
            source = report(); source.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                compile_reports(intake(source))

    def test_explicit_revision_deployment_and_staging_claim_are_required(self):
        for key in ('git_revision', 'deployment', 'environment'):
            source = report(); del source[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                compile_reports(intake(source))

    def test_content_and_release_claims_must_match_their_manifest_digest(self):
        variants = []
        source = report(); source['restored_manifest_sha256'] = 'd'*64; variants.append(source)
        source = report(); source['table_manifests']['revisions']['sha256'] = 'd'*64; variants.append(source)
        source = report(); source['release_state']['generation'] = 8; variants.append(source)
        for source in variants:
            with self.subTest(source=variants.index(source)):
                result = compile_reports(intake(source))
                self.assertEqual({row.status for row in result.values()}, {'failed'})

    def test_malformed_manifest_and_archive_claims_are_invalid(self):
        for kind in ('rows', 'hash', 'sequence', 'archive', 'relations'):
            source = report()
            if kind == 'rows': source['table_manifests']['revisions']['rows'] = True
            elif kind == 'hash': source['table_manifests']['revisions']['sha256'] = 'PRIVATE'
            elif kind == 'sequence': source['sequence_manifests']['authored_seq']['sha256'] = True
            elif kind == 'archive': source['archive_bytes'] = True
            else: source['max_relations'] = True
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                compile_reports(intake(source))

    def test_restored_table_summary_cannot_disagree_with_content_evidence(self):
        source = report(); source['restored']['revisions'] = 2
        result = compile_reports(intake(source))
        self.assertEqual({row.status for row in result.values()}, {'failed'})

    def test_time_and_loss_bounds_remain_separate_from_content_restore(self):
        source = report(); source.update(restore_seconds=2, lost_commits=1)
        result = compile_reports(intake(source))
        self.assertEqual(result['State backup and restore'].status, 'passed')
        self.assertEqual(result['Recovery time and data loss'].status, 'failed')

    def test_declared_fixture_report_is_still_refused(self):
        source = report(); source['provenance'] = 'authored-fixture'
        with self.assertRaises(ValueError):
            compile_reports(intake(source))

    async def test_dashboard_intake_records_failure_without_changing_active_release(self):
        with tempfile.TemporaryDirectory() as directory:
            app = build_managed_gateway(configuration(), Path(directory)/'owned.sqlite',
                LocalIdentity('app-test', 'operator-test'), backend_factory=lambda spec: FixtureRevision(spec.name))
            auth = {'Authorization': 'Bearer operator-test'}
            source = report(); source['checks']['content_verified'] = False
            async with httpx.AsyncClient(base_url='https://test', transport=httpx.ASGITransport(app=app)) as client:
                before = (await client.get('/internal/releases', headers=auth)).raise_for_status().json()
                response = await client.post('/internal/operations/production-review/intake', headers=auth,
                                             json=intake(source).model_dump(mode='json'))
                response.raise_for_status()
                current = (await client.get('/internal/operations/production-review', headers=auth)).raise_for_status().json()
                after = (await client.get('/internal/releases', headers=auth)).raise_for_status().json()
        checks = current['latest']['report']['checks']
        self.assertEqual(checks['State backup and restore']['status'], 'failed')
        self.assertEqual(checks['Recovery time and data loss']['status'], 'failed')
        self.assertEqual((before['active'], before['generation']), (after['active'], after['generation']))


if __name__ == '__main__':
    unittest.main()
