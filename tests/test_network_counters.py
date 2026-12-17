"""Parser/refusal tests and one owned Linux loopback check; no timeout cause claim."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from rehearsal import network_counters as counters

BOOT = "11111111-2222-3333-4444-555555555555"


def raw(*, value=3, boot=BOOT, namespace="net:[1234]", metrics=None):
    names = sorted(counters.METRICS if metrics is None else metrics)
    return (boot + "\n" + namespace + "\nTcpExt: " + " ".join(names)
            + "\nTcpExt: " + " ".join(str(value) for _ in names) + "\nIpExt: Ignored\nIpExt: 0\n").encode()


class NetworkCounterTests(unittest.TestCase):
    def test_allowlist_and_namespace_fingerprint_hide_raw_identity(self):
        value = raw()
        value = value.replace(b"IpExt: Ignored", b"IpExt: ArbitraryPrivateField")
        row = counters.snapshot(value, "caller")
        self.assertEqual(set(row["counters"]), counters.METRICS)
        self.assertEqual(row["missing"], [])
        encoded = json.dumps(row)
        for text in (BOOT, "net:[1234]", "ArbitraryPrivateField", "Ignored"):
            self.assertNotIn(text, encoded)
        self.assertEqual(counters.validate_record(row), row)

    def test_deltas_require_same_namespace_and_report_nonzero_without_attribution(self):
        first = counters.snapshot(raw(value=3), "caller")
        last = counters.snapshot(raw(value=7), "caller")
        report = counters.compare({"caller": first}, {"caller": last})
        self.assertEqual(report["sources"]["caller"]["status"], "comparable")
        self.assertEqual(set(report["sources"]["caller"]["deltas"].values()), {4})
        self.assertEqual(report["attribution"], "not established")
        self.assertEqual(report["historical_timeout_cause"], "unresolved")

    def test_replaced_boot_or_network_namespace_never_produces_delta(self):
        first = counters.snapshot(raw(), "caller")
        for options in (dict(boot="99999999-2222-3333-4444-555555555555"), dict(namespace="net:[5678]")):
            with self.subTest(options=options):
                last = counters.snapshot(raw(value=10, **options), "caller")
                result = counters.compare({"caller": first}, {"caller": last})["sources"]["caller"]
                self.assertEqual(result, {"status": "namespace_changed"})

    def test_missing_unavailable_and_partial_metrics_are_explicit(self):
        row = counters.snapshot(raw(metrics={"ListenDrops"}), "caller")
        result = counters.compare({"caller": row}, {"caller": row})["sources"]["caller"]
        self.assertEqual(result["status"], "partial_metrics")
        self.assertEqual(result["deltas"], {"ListenDrops": 0})
        self.assertEqual(len(result["missing"]), len(counters.METRICS) - 1)
        absent = counters.unavailable("caller")
        self.assertEqual(counters.compare({"caller": absent}, {"caller": row})["sources"]["caller"],
                         {"status": "capture_unavailable"})
        node = counters.snapshot(raw(), "node")
        self.assertEqual(counters.compare({"caller": row}, {"node": node})["sources"]["caller"],
                         {"status": "source_missing"})

    def test_counter_decrease_and_clock_reversal_never_produce_delta(self):
        first = counters.snapshot(raw(value=10), "caller")
        last = counters.snapshot(raw(value=9), "caller")
        self.assertEqual(counters.compare({"caller": first}, {"caller": last})["sources"]["caller"],
                         {"status": "counter_decreased"})
        last = deepcopy(first); last["collected_at_utc"] = "2000-01-01T00:00:00+00:00"
        self.assertEqual(counters.compare({"caller": first}, {"caller": last})["sources"]["caller"],
                         {"status": "clock_reversed"})

    def test_malformed_duplicate_negative_overflow_and_oversize_proc_refused(self):
        good = raw()
        for value in (b"", good.replace(b"TcpExt: 3", b"TcpExt: -1", 1),
                      good.replace(b"TcpExt: 3", b"TcpExt: 18446744073709551616", 1),
                      good.replace(b"IpExt: Ignored", b"TcpExt: Ignored"),
                      good.replace(b"ListenDrops ListenOverflows", b"ListenDrops ListenDrops"),
                      good + b"orphan\n", b"a" * (counters.LIMIT + 1), good.replace(b"net:[1234]", b"/private/credential")):
            with self.subTest(value=value[:40]), self.assertRaises(ValueError):
                counters.snapshot(value, "caller")

    def test_invalid_source_and_untrusted_fields_refused(self):
        with self.assertRaises(ValueError):
            counters.snapshot(raw(), "https://private.example/secret")
        first = counters.snapshot(raw(), "caller")
        for key, value in (("unexpected", "private"), ("namespace_sha256", "not-a-digest"),
                           ("schema_version", True), ("available", "true"), ("missing", [])):
            row = deepcopy(first); row[key] = value
            if key == "missing":
                row["counters"].pop("ListenDrops")
            with self.subTest(key=key), self.assertRaises(ValueError):
                counters.validate_record(row)
        with self.assertRaises(ValueError):
            counters.compare({"node": first}, {"caller": first})

    def test_unknown_or_boolean_counter_values_and_naive_clock_refused(self):
        first = counters.snapshot(raw(), "caller")
        for row in (dict(first, counters={"ListenDrops": True}), dict(first, counters={"Unknown": 1}),
                    dict(first, collected_at_utc="2026-12-14T12:00:00"),
                    dict(first, collected_at_utc="2026-12-14T12:00:00+04:00")):
            with self.assertRaises(ValueError):
                counters.validate_record(row)

    def test_jsonl_duplicates_nonfinite_and_missing_coverage_refused(self):
        row = counters.snapshot(raw(), "caller")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "records.jsonl"
            good = json.dumps(row)
            for text in (good + "\n" + good, "", good.replace('"schema_version": 1', '"schema_version": 1,"schema_version": 1'),
                         good.replace('"ListenDrops": 3', '"ListenDrops": NaN')):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    counters.read_records(path)

    def test_cli_capture_refusal_is_sanitized_and_nonzero(self):
        output = io.StringIO()
        stdin = type("Input", (), {"buffer": io.BytesIO(b"/private/path Bearer never-publish")})()
        with patch("sys.stdin", stdin), redirect_stdout(output):
            code = counters.main(["capture", "--source", "caller"])
        self.assertEqual(code, 2)
        row = json.loads(output.getvalue())
        self.assertFalse(row["available"])
        self.assertNotIn("private", output.getvalue())
        self.assertNotIn("Bearer", output.getvalue())

    def test_compare_cli_and_input_size_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            first, last = Path(temp) / "first", Path(temp) / "last"
            first.write_text(json.dumps(counters.snapshot(raw(value=3), "caller")))
            last.write_text(json.dumps(counters.snapshot(raw(value=4), "caller")))
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(counters.main(["compare", str(first), str(last)]), 0)
            self.assertEqual(json.loads(output.getvalue())["sources"]["caller"]["deltas"]["ListenDrops"], 1)
            first.write_bytes(b" " * (counters.LIMIT + 1))
            with self.assertRaises(ValueError):
                counters.read_records(first)

    @unittest.skipUnless(Path("/proc/net/netstat").is_file(), "Requires Linux proc counters.")
    def test_native_linux_snapshot_around_owned_loopback_connection(self):
        first = counters.local_snapshot()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0)); listener.listen(1); listener.settimeout(2)
            with socket.create_connection(listener.getsockname(), timeout=2):
                connection, _ = listener.accept(); connection.close()
        last = counters.local_snapshot()
        result = counters.compare({"local": first}, {"local": last})["sources"]["local"]
        self.assertIn(result["status"], {"comparable", "partial_metrics"})
        # Other traffic shares these counters; neither zero drops nor per-request attribution is asserted.


if __name__ == "__main__":
    unittest.main()
