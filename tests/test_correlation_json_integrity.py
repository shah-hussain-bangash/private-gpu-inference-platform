"""Ambiguous JSON must not silently rewrite retained failure evidence."""

from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import unittest
import zipfile

from rehearsal import correlation_audit, replacement_audit
from rehearsal.trace_gateway import PREFIX, filter_records
import test_correlation_audit as correlation_fixture
import test_replacement_audit as replacement_fixture


class CorrelationJsonIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.fixture = correlation_fixture.AuditTests('test_complete_fixture_and_cli')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def reject(self, path, before, after):
        raw = path.read_text()
        self.assertIn(before,raw)
        path.write_text(raw.replace(before,after,1),encoding='utf-8')
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(correlation_audit.main([str(self.fixture.root)]),2)
        self.assertNotIn('PRIVATE',output.getvalue())
        self.assertNotIn(str(self.fixture.root),output.getvalue())
        self.assertFalse(json.loads(output.getvalue())['passed'])

    def test_duplicate_outcome_in_caller_cannot_hide_failure(self):
        self.reject(self.fixture.root/'isolated-stable-observations.json',
                    '"outcome": "completed"','"outcome":"client_timeout","outcome": "completed"')

    def test_duplicate_checkpoint_type_cannot_rewrite_record(self):
        self.reject(self.fixture.root/'isolated-correlation/kind-isolated-phases.progress.jsonl',
                    '"type": "request"','"type":"PRIVATE-conflict","type": "request"')

    def test_duplicate_trace_event_cannot_hide_failure(self):
        self.reject(self.fixture.root/'isolated-correlation/trace-owned.json',
                    '"event": "request.received"','"event":"request.failed","event": "request.received"')

    def test_boolean_schema_is_not_version_one(self):
        for name in ('isolated-stable-observations.json','isolated-correlation/trace-owned.json'):
            self.fixture.write()
            with self.subTest(file=name):
                self.reject(self.fixture.root/name,'"schema_version": 1','"schema_version": true')

    def test_nonfinite_ignored_metadata_is_still_invalid_json(self):
        for value in ('NaN','Infinity','-Infinity','1e999'):
            self.fixture.write()
            with self.subTest(value=value):
                self.reject(self.fixture.root/'isolated-stable-observations.json',
                            '{','{"PRIVATE-unused":'+value+',')

    def test_replacement_reports_and_trace_files_reject_ambiguity(self):
        fixture = replacement_fixture.ReplacementAuditTests('test_complete_fixture_and_cli')
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        for name,key,value in (
            ('release-stable.json','outcome','completed'),
            ('replacement-stable-correlation/trace-fixture-stable-gateway.json','event','request.received'),
        ):
            fixture.write()
            path = fixture.root/name
            raw = path.read_text().replace('"'+key+'": "'+value+'"',
                '"'+key+'":"PRIVATE-conflict","'+key+'": "'+value+'"',1)
            path.write_text(raw,encoding='utf-8')
            output = io.StringIO()
            with self.subTest(file=name),redirect_stdout(output):
                self.assertEqual(replacement_audit.main([str(fixture.root)]),2)
            self.assertNotIn('PRIVATE',output.getvalue())

    def test_trace_filter_counts_ambiguous_and_nonfinite_rows_as_rejected(self):
        row = dict(probe_id='a'*32,component='gateway',event='request.received',
                   monotonic_seconds=1,elapsed_ms=0)
        raw = json.dumps(row)
        variants = [raw.replace('"event":','"event":"request.failed","event":'),
                    raw.replace('"event":','"ev\\u0065nt":"request.failed","event":'),
                    raw.replace('{','{"PRIVATE-unused":NaN,',1)]
        for value in variants:
            with self.subTest(raw=value):
                result = filter_records([PREFIX+value])
                self.assertEqual(result['records'],[])
                self.assertEqual(result['rejected_or_overflow_rows'],1)

    def test_latest_retained_connect_timeout_stays_failed_under_strict_decode(self):
        root = Path(__file__).resolve().parents[1]
        archive = root/'evidence/kubernetes-correlation-49471007539.zip'
        self.assertEqual(sha256(archive.read_bytes()).hexdigest(),
                         'dfa25fedf41c1b12ffab1c4f82eace63f6398b56219b6192ad9a0ae3ac83d486')
        (self.fixture.root/'isolated-correlation/trace-owned.json').unlink()
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                target = (self.fixture.root/name).resolve()
                self.assertTrue(target.is_relative_to(self.fixture.root.resolve()))
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(z.read(name))
        result = correlation_audit.audit(self.fixture.root)
        self.assertFalse(result['passed'])
        self.assertEqual(result['requests'],82)
        self.assertEqual(result['computed_summary']['request_outcomes'],{'completed':81,'client_timeout':1})
        self.assertEqual(result['gateway_ids_and_outcomes_matched'],81)
        self.assertEqual(result['trace_rows'],2709)
        expected = json.loads((root/'evidence/correlation-audit-49471007539.json').read_text())
        expected['checks'].update(capture_error_marker_absent=True, capture_pending_marker_absent=True)
        self.assertEqual(result, expected)
        self.assertTrue(result['checks']['checkpoint_requests_match'])
        self.assertTrue(result['checks']['trace_export_not_truncated'])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(correlation_audit.main([str(self.fixture.root)]),1)


if __name__=='__main__':
    unittest.main()
