"""Read allowlisted Linux namespace counters; diagnostics, never request attribution."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from rehearsal.evidence_json import strict_loads

LIMIT = 262144
METRICS = frozenset({"ListenOverflows", "ListenDrops", "TCPTimeouts", "TCPSynRetrans",
    "TCPReqQFullDoCookies", "TCPReqQFullDrop", "SyncookiesSent", "SyncookiesRecv", "SyncookiesFailed", "TCPBacklogDrop"})
SOURCE = re.compile(r"(?:local|caller|node|gateway-[a-z0-9][a-z0-9-]{0,100})")
BOOT = re.compile(r"[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}")
NETNS = re.compile(r"net:\[[0-9]{1,20}\]")
SHA = re.compile(r"[a-f0-9]{64}")
SCOPE = "Linux network-namespace aggregate diagnostics; not per-request attribution or recovery acceptance"


def valid_source(source):
    if not isinstance(source, str) or not SOURCE.fullmatch(source):
        raise ValueError("Invalid counter source.")
    return source


def snapshot(raw, source):
    valid_source(source)
    if not isinstance(raw, bytes) or len(raw) > LIMIT:
        raise ValueError("Invalid counter input.")
    lines = raw.decode("ascii").splitlines()
    if len(lines) < 4 or not BOOT.fullmatch(lines[0]) or not NETNS.fullmatch(lines[1]):
        raise ValueError("Missing counter namespace identity.")
    rows = [line.split() for line in lines[2:] if line.strip()]
    if len(rows) % 2 or len(rows) > 32:
        raise ValueError("Invalid counter rows.")
    counters = None
    protocols = set()
    for header, values in zip(rows[::2], rows[1::2]):
        if (not header or header[0] != values[0] or len(header) != len(values)
                or header[0] in protocols or len(set(header[1:])) != len(header[1:])):
            raise ValueError("Ambiguous counter rows.")
        protocols.add(header[0])
        if any(not value.isascii() or not value.isdecimal() or len(value) > 20
               or int(value) > 2**64 - 1 for value in values[1:]):
            raise ValueError("Invalid counter values.")
        if header[0] == "TcpExt:":
            counters = {key: int(value) for key, value in zip(header[1:], values[1:]) if key in METRICS}
    if counters is None:
        raise ValueError("Missing TCP extended counters.")
    return dict(schema_version=1, scope=SCOPE, source=source, available=True,
        collected_at_utc=datetime.now(timezone.utc).isoformat(),
        namespace_sha256=sha256((lines[0] + "\n" + lines[1]).encode()).hexdigest(),
        counters=counters, missing=sorted(METRICS - counters.keys()))


def unavailable(source):
    return dict(schema_version=1, scope=SCOPE, source=valid_source(source), available=False,
                reason="counter_capture_unavailable_or_invalid")


def local_snapshot():
    raw = (Path("/proc/sys/kernel/random/boot_id").read_bytes().strip() + b"\n"
           + str(Path("/proc/self/ns/net").readlink()).encode() + b"\n"
           + Path("/proc/net/netstat").read_bytes())
    return snapshot(raw, "local")


def validate_record(row):
    if not isinstance(row, dict) or type(row.get("schema_version")) is not int or row["schema_version"] != 1:
        raise ValueError("Invalid counter record.")
    valid_source(row.get("source"))
    if row.get("scope") != SCOPE or type(row.get("available")) is not bool:
        raise ValueError("Invalid counter record scope.")
    fields = {"schema_version", "scope", "source", "available"}
    if not row["available"]:
        if set(row) != fields | {"reason"} or row["reason"] != "counter_capture_unavailable_or_invalid":
            raise ValueError("Invalid unavailable record.")
        return row
    if set(row) != fields | {"collected_at_utc", "namespace_sha256", "counters", "missing"}:
        raise ValueError("Unexpected counter fields.")
    if not isinstance(row["namespace_sha256"], str) or not SHA.fullmatch(row["namespace_sha256"]):
        raise ValueError("Invalid namespace fingerprint.")
    if not isinstance(row["collected_at_utc"], str):
        raise ValueError("Invalid capture clock.")
    stamp = datetime.fromisoformat(row["collected_at_utc"])
    if stamp.utcoffset() is None or stamp.utcoffset().total_seconds() != 0:
        raise ValueError("Capture clock must be UTC.")
    counters, missing = row["counters"], row["missing"]
    if (not isinstance(counters, dict) or not set(counters) <= METRICS
            or any(type(value) is not int or not 0 <= value < 2**64 for value in counters.values())
            or not isinstance(missing, list) or missing != sorted(METRICS - counters.keys())):
        raise ValueError("Invalid counter coverage.")
    return row


def read_records(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Counter records exceed limit.")
    rows = [validate_record(strict_loads(line)) for line in raw.splitlines() if line.strip()]
    if not 1 <= len(rows) <= 32 or len({row["source"] for row in rows}) != len(rows):
        raise ValueError("Missing or duplicate counter sources.")
    return {row["source"]: row for row in rows}


def compare(before, after):
    for records in (before, after):
        if not isinstance(records, dict) or not 1 <= len(records) <= 32:
            raise ValueError("Invalid counter source collection.")
        for source, row in records.items():
            validate_record(row)
            if row["source"] != source:
                raise ValueError("Counter source key differs from its record.")
    result = {}
    for source in sorted(before.keys() | after.keys()):
        first, last = before.get(source), after.get(source)
        if first is None or last is None:
            result[source] = {"status": "source_missing"}; continue
        validate_record(first); validate_record(last)
        if not first["available"] or not last["available"]:
            result[source] = {"status": "capture_unavailable"}; continue
        if first["namespace_sha256"] != last["namespace_sha256"]:
            result[source] = {"status": "namespace_changed"}; continue
        if datetime.fromisoformat(last["collected_at_utc"]) < datetime.fromisoformat(first["collected_at_utc"]):
            result[source] = {"status": "clock_reversed"}; continue
        common = first["counters"].keys() & last["counters"].keys()
        if any(last["counters"][key] < first["counters"][key] for key in common):
            result[source] = {"status": "counter_decreased"}; continue
        result[source] = dict(status="comparable" if common == METRICS else "partial_metrics",
            deltas={key: last["counters"][key] - first["counters"][key] for key in sorted(common)},
            missing=sorted(METRICS - common))
    return dict(schema_version=1, scope=SCOPE, sources=result, attribution="not established",
                historical_timeout_cause="unresolved")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    capture = sub.add_parser("capture"); capture.add_argument("--source", required=True)
    sub.add_parser("local")
    delta = sub.add_parser("compare"); delta.add_argument("before", type=Path); delta.add_argument("after", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == "capture":
            result = snapshot(sys.stdin.buffer.read(LIMIT + 1), args.source)
        elif args.action == "local":
            result = local_snapshot()
        else:
            result = compare(read_records(args.before), read_records(args.after))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, UnicodeError):
        if args.action == "capture" and SOURCE.fullmatch(args.source):
            print(json.dumps(unavailable(args.source), sort_keys=True))
        else:
            print(json.dumps({"schema_version": 1, "error": "counter_input_unavailable_or_invalid"}))
        return 2
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
