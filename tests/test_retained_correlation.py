"""Synthetic filtered-trace joins; no server, cluster or real incident required."""
import json
import unittest
from unittest.mock import patch

from rehearsal import retained_timeout as audit
import test_retained_timeout as archive_fixture


class RetainedCorrelationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = archive_fixture.RetainedTimeoutTests(
            "test_pinned_archive_crc_and_unique_suffix_selection")
        self.fixture.setUp()
        self.failed, self.good = "a" * 32, "b" * 32

    def row(self, pid, component="gateway", event="request.received", **extra):
        return {
            "probe_id": pid, "component": component, "event": event,
            "monotonic_seconds": 10, "elapsed_ms": 0, **extra,
        }

    def trace(self, rows, *, rejected=0):
        return json.dumps({
            "schema_version": 1, "records": rows, "rejected_or_overflow_rows": rejected,
        }).encode()

    def inspect(self, files, *, prefix=""):
        entries = [(prefix + name, data) for name, data in self.fixture.files.items()]
        entries += [(prefix + name, data) for name, data in files]
        raw, metadata, pin = self.fixture.bundle(entries)
        audit.archive_inputs(raw, metadata, expected=pin)
        return audit.correlate_server(raw, self.failed, [self.failed, self.good])

    def test_positive_server_matches_export_only_allowlisted_fields(self):
        result = self.inspect([
            ("promotion-correlation/trace-owned-gateway.json", self.trace([
                self.row(self.failed, request_id="c" * 32, PRIVATE="must-not-export"),
                self.row(self.failed, event="gateway.observation", outcome="completed", PRIVATE="secret"),
                self.row(self.good),
            ])),
            ("promotion-correlation/trace-owned-vllm.json", self.trace([
                self.row(self.failed, "upstream"), self.row(self.good, "upstream"),
            ])),
        ], prefix="archive-root/")
        self.assertEqual(result["inspection_status"], "matching_server_records_retained")
        self.assertEqual(result["matching_server_record_count"], 3)
        self.assertEqual(result["successful_caller_ids_with_server_records"], 1)
        self.assertEqual(result["caller_ids_with_any_server_record"], 2)
        self.assertEqual(result["caller_ids_with_server_records_by_component"]["upstream"], 2)
        self.assertFalse(result["root_cause_established"])
        self.assertFalse(result["cross_process_clock_comparison_performed"])
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertNotIn("secret", json.dumps(result))
        self.assertNotIn("owned-", json.dumps(result))
        self.assertTrue(all("sha256" in f for f in result["trace_file_receipts"]))

    def test_absent_match_retains_positive_controls_without_claiming_nonreceipt(self):
        result = self.inspect([
            ("promotion-correlation/trace-owned-gateway.json", self.trace([self.row(self.good)])),
        ])
        self.assertEqual(result["inspection_status"], "no_match_in_retained_trace_files")
        self.assertEqual(result["matching_server_record_count"], 0)
        self.assertEqual(result["successful_caller_ids_with_server_records"], 1)
        self.assertIn("not proof of non-receipt", result["scope"])
        self.assertFalse(result["window_coverage_validated"])

    def test_no_trace_files_is_unavailable_and_other_capture_roots_are_not_joined(self):
        result = self.inspect([
            ("isolated-correlation/trace-owned-gateway.json", self.trace([self.row(self.failed)])),
            ("promotion-correlation/nested/trace-owned-gateway.json", self.trace([self.row(self.failed)])),
        ])
        self.assertEqual(result["inspection_status"], "no_trace_files_retained")
        self.assertEqual(result["trace_files_scanned"], 0)
        self.assertEqual(result["matching_server_record_count"], 0)

    def test_capture_markers_rejected_rows_and_limits_are_visible(self):
        result = self.inspect([
            ("promotion-correlation/capture-errors.txt", b"PRIVATE-content-not-exported"),
            ("promotion-correlation/capture-pending.txt", b"PRIVATE-content-not-exported"),
            ("promotion-correlation/trace-owned-gateway.json", self.trace([
                self.row(self.good, event="trace.limit_reached"),
            ], rejected=2)),
        ])
        self.assertTrue(result["capture_error_marker_present"])
        self.assertTrue(result["capture_pending_marker_present"])
        self.assertTrue(result["trace_limit_marker_present"])
        self.assertTrue(result["capture_limitations_reported"])
        self.assertEqual(result["reported_rejected_or_overflow_rows"], 2)
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_malformed_trace_cannot_be_reported_as_an_absent_match(self):
        cases = [
            b'{"schema_version":1,"schema_version":1}',
            self.trace([]).replace(b'"schema_version": 1', b'"schema_version": true'),
            self.trace([self.row(self.good)], rejected=-1),
            self.trace([self.row(self.good, component="PRIVATE")]),
            self.trace([self.row(self.good, elapsed_ms=float("nan"))]),
            self.trace([self.row("invalid-id")]),
            self.trace([[]]),
        ]
        for data in cases:
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.inspect([("promotion-correlation/trace-owned-gateway.json", data)])

    def test_trace_file_row_and_match_bounds_are_enforced(self):
        files = [
            ("promotion-correlation/trace-one-gateway.json", self.trace([
                self.row(self.failed), self.row(self.good),
            ])),
            ("promotion-correlation/trace-two-vllm.json", self.trace([self.row(self.failed, "upstream")])),
        ]
        for limit in ("MAX_TRACE_FILES", "MAX_TRACE_ROWS", "MAX_MATCHING_SERVER_ROWS"):
            with self.subTest(limit=limit), patch.object(audit, limit, 1), self.assertRaises(ValueError):
                self.inspect(files)
        with self.assertRaises(ValueError):
            self.inspect([("promotion-correlation/trace-INVALID-gateway.json", self.trace([]))])

    def test_caller_records_are_not_mistaken_for_server_receipt(self):
        result = self.inspect([
            ("promotion-correlation/trace-owned-gateway.json", self.trace([
                self.row(self.failed, "caller", event="caller.failure"),
                self.row(self.good, "gateway_httpx", event="connection.connect_tcp.complete"),
            ])),
        ])
        self.assertEqual(result["rows_by_component"]["caller"], 1)
        self.assertEqual(result["matching_server_record_count"], 0)
        self.assertEqual(result["successful_caller_ids_with_server_records"], 1)
        self.assertFalse(result["root_cause_established"])
