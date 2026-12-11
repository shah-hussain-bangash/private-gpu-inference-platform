"""Offline copies and injected corruption; no held-out model calls or approvals."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from rehearsal.workstation_audit import (
    DATA_FILES, PROVENANCE, RAW, REPLAY, REPLAY_SOURCES, ROOT, audit, main,
)


class WorkstationAuditTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT/'evaluation', self.root/'evaluation')
        names = DATA_FILES | REPLAY_SOURCES | {PROVENANCE, REPLAY, 'evidence/quality-serving-recovery.json'}
        for name in names:
            target = self.root/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT/name, target)

    def test_retained_bundle_verifies_but_remains_blocked_without_requests(self):
        with patch('rehearsal.evaluate.sample', new_callable=AsyncMock,
                   side_effect=AssertionError('No inference allowed')) as sample:
            report = audit(self.root)
        sample.assert_not_awaited()
        self.assertEqual(report['audit_status'], 'verified')
        self.assertEqual(report['release_decision'], 'block')
        self.assertEqual(report['heldout_review'], 'pending')
        self.assertEqual(report['checks']['exact_data_files'], 7)
        self.assertFalse(report['gates']['execution_completed'])
        self.assertFalse(report['gates']['heldout'])

    def test_changed_data_frozen_input_or_replay_source_is_rejected(self):
        for name in (RAW, 'evaluation/heldout-review-v2.json', 'rehearsal/workstation_provenance.py'):
            path = self.root/name
            raw = path.read_bytes()
            with self.subTest(name=name):
                path.write_bytes(raw+b'\n')
                with self.assertRaises(ValueError):
                    audit(self.root)
                path.write_bytes(raw)

    def test_decision_or_delta_drift_is_rejected(self):
        path = self.root/REPLAY
        original = path.read_bytes()
        for key in ('current_decision', 'changed_gates'):
            report = json.loads(original)
            report[key] = {}
            with self.subTest(key=key):
                path.write_text(json.dumps(report), encoding='utf-8')
                with self.assertRaises(ValueError):
                    audit(self.root)
                path.write_bytes(original)

    def test_manifest_cannot_omit_required_files_or_introduce_external_paths(self):
        path = self.root/PROVENANCE
        original = path.read_bytes()
        for key, replacement in (('files_sha256', {}), ('frozen_inputs_sha256', {}),
                                  ('files_sha256', {'../../PRIVATE': '0'*64})):
            report = json.loads(original)
            report[key] = replacement
            with self.subTest(key=key, omitted=not replacement):
                path.write_text(json.dumps(report), encoding='utf-8')
                with self.assertRaises(ValueError):
                    audit(self.root)
                path.write_bytes(original)

    def test_ambiguous_or_nonfinite_manifest_json_is_rejected(self):
        for raw in (b'{"files_sha256":{},"files_sha256":{}}', b'{"value":NaN}', b'{"value":1e999}'):
            with self.subTest(raw=raw):
                (self.root/PROVENANCE).write_bytes(raw)
                with self.assertRaises(ValueError):
                    audit(self.root)

    def test_cli_distinguishes_verified_block_from_invalid_and_redacts_errors(self):
        for effect, expected in ((lambda: audit(self.root), 1),
                                 (lambda: (_ for _ in ()).throw(ValueError('PRIVATE payload')), 2)):
            output = io.StringIO()
            with patch('rehearsal.workstation_audit.audit', side_effect=effect), redirect_stdout(output):
                self.assertEqual(main([]), expected)
            report = json.loads(output.getvalue())
            self.assertEqual(report['release_decision'], 'block')
            self.assertEqual(report['audit_status'], 'verified' if expected == 1 else 'invalid')
            self.assertNotIn('PRIVATE', output.getvalue())
