"""Authored complete traces plus capture errors must not become passed audits."""

from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import unittest

from rehearsal import correlation_audit, replacement_audit
import test_correlation_audit as isolated_fixture
import test_replacement_audit as replacement_fixture


class CaptureMarkerAuditTests(unittest.TestCase):
    def setUp(self):
        self.isolated = isolated_fixture.AuditTests('test_complete_fixture_and_cli')
        self.isolated.setUp(); self.addCleanup(self.isolated.doCleanups)
        self.replacement = replacement_fixture.ReplacementAuditTests()
        self.replacement.setUp(); self.addCleanup(self.replacement.doCleanups)

    def test_isolated_capture_error_blocks_despite_complete_request_receipts(self):
        marker = self.isolated.root / 'isolated-correlation/capture-errors.txt'
        marker.write_bytes(b'PRIVATE operator text; timeout')
        result = correlation_audit.audit(self.isolated.root)
        self.assertFalse(result['passed'])
        self.assertEqual(result['gateway_ids_and_outcomes_matched'], 2)
        self.assertFalse(result['checks']['capture_error_marker_absent'])
        self.assertEqual(result['input_sha256']['isolated-correlation/capture-errors.txt'],
                         sha256(marker.read_bytes()).hexdigest())
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(correlation_audit.main([str(self.isolated.root)]), 1)
        self.assertNotIn('PRIVATE', output.getvalue())

    def test_empty_pending_marker_blocks_terminated_capture(self):
        marker = self.isolated.root / 'isolated-correlation/capture-pending.txt'
        marker.write_bytes(b'')
        result = correlation_audit.audit(self.isolated.root)
        self.assertFalse(result['passed'])
        self.assertFalse(result['checks']['capture_pending_marker_absent'])
        self.assertTrue(result['checks']['capture_error_marker_absent'])
        self.assertEqual(result['requests'], 2)

    def test_replacement_markers_block_each_stage_without_changing_quality_gate(self):
        for stage in replacement_audit.STAGES:
            for name, key in (('capture-errors.txt', 'capture_error_marker_absent'),
                              ('capture-pending.txt', 'capture_pending_marker_absent')):
                marker = self.replacement.root / f'replacement-{stage}-correlation/{name}'
                marker.write_bytes(b'')
                with self.subTest(stage=stage, name=name):
                    result = replacement_audit.audit(self.replacement.root)
                    self.assertFalse(result['passed'])
                    self.assertFalse(result['stages'][stage]['checks'][key])
                    self.assertEqual(result['stages'][stage]['joined_requests'], 24)
                    self.assertEqual(result['stages'][stage]['recomputed_decision'],
                                     'block' if stage == 'candidate' else 'allow')
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(replacement_audit.main([str(self.replacement.root)]), 1)
                marker.unlink()

    def test_legacy_marker_absence_preserves_existing_audits(self):
        self.assertTrue(correlation_audit.audit(self.isolated.root)['passed'])
        self.assertTrue(replacement_audit.audit(self.replacement.root)['passed'])
        self.assertFalse(any('capture-' in key for key in
                             correlation_audit.audit(self.isolated.root)['input_sha256']))

    def test_marker_directory_is_invalid_sanitized_input(self):
        for fixture, module, folder in (
            (self.isolated, correlation_audit, 'isolated-correlation'),
            (self.replacement, replacement_audit, 'replacement-stable-correlation'),
        ):
            (fixture.root / folder / 'capture-errors.txt').mkdir()
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(module.main([str(fixture.root)]), 2)
            self.assertNotIn(str(fixture.root), output.getvalue())
            self.assertIn('invalid_or_unavailable', output.getvalue())

    def test_oversized_marker_is_invalid_without_exporting_contents(self):
        marker = self.isolated.root / 'isolated-correlation/capture-pending.txt'
        marker.write_bytes(b'PRIVATE' + b'x' * correlation_audit.MAX_BYTES)
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(correlation_audit.main([str(self.isolated.root)]), 2)
        self.assertNotIn('PRIVATE', output.getvalue())
        self.assertFalse(json.loads(output.getvalue())['passed'])

    @unittest.skipIf(os.name == 'nt', 'POSIX symlink fixture; no Windows privilege change.')
    def test_marker_symlink_is_invalid_and_not_followed(self):
        target = self.isolated.root / 'private-target'
        target.write_text('PRIVATE')
        (self.isolated.root / 'isolated-correlation/capture-errors.txt').symlink_to(target)
        with self.assertRaises(ValueError):
            correlation_audit.audit(self.isolated.root)


if __name__ == '__main__':
    unittest.main()
