"""Authored manifests and mocked PostgreSQL commands; no existing database is touched."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from platform_local.production_evidence import TABLES
from rehearsal import shared_recovery as recovery


def records():
    return [dict(kind='catalog', version=160000, relation_count=len(TABLES)+1, unsupported=0),
            *[dict(kind='table', name=name, rows=['a'*64]) for name in TABLES],
            dict(kind='sequence', name='authored_seq', state=[3, True]),
            dict(kind='release', state=dict(generation=7, active='candidate', previous='stable'))]


def encode(rows):
    return '\n'.join(json.dumps(row) for row in rows).encode()


class RestoreManifestSchemaTests(unittest.TestCase):
    def reject(self, rows):
        with self.assertRaises(recovery.CheckFailed):
            recovery.parse_manifest(encode(rows), 2)

    def test_catalog_numbers_require_real_integers(self):
        for key, value in (('version', True), ('version', 160000.0), ('version', '160000'),
                           ('relation_count', float(len(TABLES)+1)), ('unsupported', False)):
            rows = records(); rows[0][key] = value
            with self.subTest(key=key, value=value):
                self.reject(rows)

    def test_hash_keyed_dictionary_cannot_impersonate_row_array(self):
        rows = records(); rows[1]['rows'] = {'a'*64: None}
        self.reject(rows)

    def test_release_state_requires_named_string_revisions_and_complete_shape(self):
        for changes in ({'active': True}, {'previous': 7}, {'active': ''}, {'extra': 'PRIVATE'}):
            rows = records(); rows[-1]['state'].update(changes)
            with self.subTest(changes=changes):
                self.reject(rows)
        rows = records(); del rows[-1]['state']['active']; self.reject(rows)

    def test_duplicate_keys_and_nonfinite_json_are_refused(self):
        raw = encode(records())
        for malformed in (raw.replace(b'"version": 160000', b'"version": 1, "version": 160000', 1),
                          raw.replace(b'"version": 160000', b'"extra": NaN, "version": 160000', 1)):
            with self.subTest(raw=malformed[:20]), self.assertRaises(recovery.CheckFailed):
                recovery.parse_manifest(malformed, 2)

    def test_nonobject_or_missing_record_fields_raise_manifest_failure(self):
        for malformed in ([], None, {'kind': 'table'}, {'kind': []}):
            rows = records(); rows[1] = malformed
            with self.subTest(value=malformed):
                self.reject(rows)

    def test_sequence_requires_an_array_and_actual_integer_boolean_state(self):
        for state in ({'0': 3, '1': True}, [True, True], [3.0, True], [3, 1]):
            rows = records(); rows[-2]['state'] = state
            with self.subTest(state=state):
                self.reject(rows)

    def test_relation_name_cannot_appear_as_both_table_and_sequence(self):
        rows = records(); rows[-2]['name'] = TABLES[0]; self.reject(rows)

    def test_unknown_fields_and_invalid_relation_names_are_refused(self):
        for index, changes in ((0, {'extra': 'PRIVATE'}), (1, {'extra': 1}),
                               (1, {'name': 7}), (1, {'name': ''}), (-2, {'extra': 1})):
            rows = records(); rows[index].update(changes)
            with self.subTest(index=index, changes=changes):
                self.reject(rows)

    def test_duplicate_row_hashes_and_negative_sequence_values_remain_valid(self):
        rows = records(); table = next(row for row in rows if row.get('kind') == 'table' and row['name'] != 'release_state')
        table['rows'] = ['a'*64, 'a'*64]; rows[-2]['state'] = [-3, False]
        result = recovery.parse_manifest(encode(rows), 2)
        self.assertEqual(result['tables'][table['name']]['rows'], 2)
        self.assertIn('authored_seq', result['sequences'])

    def test_direct_parser_row_bound_is_validated(self):
        for bound in (False, 0, recovery.MAX_ROWS+1):
            with self.subTest(bound=bound), self.assertRaises(recovery.CheckFailed):
                recovery.parse_manifest(encode(records()), bound)

    def verify(self, destination, *, malformed_source=False):
        invalid = records(); invalid[1]['rows'] = {'a'*64: 'PRIVATE'}
        calls = []
        def command(tool, args, service, **kwargs):
            calls.append(tool)
            if tool == 'pg_dump':
                Path(args[-1]).write_bytes(b'owned fixture dump')
            if tool == 'psql':
                return encode(invalid if malformed_source or service == 'target' else records())
            return b''
        with patch.object(recovery, 'database_identity', side_effect=lambda service: service.encode()), \
                patch.object(recovery, 'target_object_count', return_value=0), \
                patch.object(recovery, 'command', side_effect=command):
            with self.assertRaises(recovery.RestoreVerificationFailed) as caught:
                recovery.verify('source', 'target', destination, max_rows=2)
        self.assertNotIn('PRIVATE', json.dumps(caught.exception.report))
        self.assertFalse(destination.exists())
        return caught.exception.report, calls

    def test_invalid_source_manifest_prevents_dump_restore_and_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            report, calls = self.verify(Path(directory)/'archive.dump', malformed_source=True)
        self.assertEqual(calls, ['psql'])
        self.assertEqual(report['failed_phase'], 'source_manifest')
        self.assertFalse(report['checks']['restore_completed'])

    def test_invalid_restored_manifest_prevents_archive_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            report, calls = self.verify(Path(directory)/'archive.dump')
        self.assertEqual(calls, ['psql', 'pg_dump', 'pg_restore', 'psql'])
        self.assertEqual(report['failed_phase'], 'content_verification')
        self.assertTrue(report['checks']['restore_completed'])
        self.assertFalse(report['checks']['content_verified'])
        self.assertFalse(report['checks']['archive_published'])


if __name__ == '__main__':
    unittest.main()
