"""Offline inspection of one pinned synthetic CI incident; never runs inference."""
import argparse
from collections import Counter
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import zipfile


PIN = {
    "artifact_id": 17514344315,
    "run_id": 50982445492,
    "source_revision": "ed0ad088cb7b88286423ed3b793f05bef8b12ea0",
    "size": 842031,
    "sha256": "e6524371e93442a7de0cf5c4a6844d7861ef11001868c1e1eeed2fbb1df1c363",
}
CALLER = "promotion-caller-observations.json"
CHECKPOINT = "promotion-correlation/kind-promotion-phases.progress.jsonl"
MAX_ARCHIVE = 8 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_MEMBER = 8 * 1024 * 1024
MAX_MEMBERS = 512
HEX = re.compile(r"[0-9a-f]{32}")
HTTP_EVENTS = {
    stage + "." + suffix
    for stage in (
        "connection.connect_tcp", "connection.start_tls", "http11.send_request_headers",
        "http11.send_request_body", "http11.receive_response_headers",
        "http11.receive_response_body", "http11.response_closed",
    )
    for suffix in ("started", "complete", "failed")
}
EVENTS = HTTP_EVENTS | {"caller.first_delta", "caller.network_error", "caller.failure", "response.headers"}
ERRORS = {
    "CancelledError", "TimeoutError", "ReadTimeout", "WriteTimeout", "ConnectTimeout",
    "PoolTimeout", "ReadError", "WriteError", "ConnectError", "CloseError",
    "RemoteProtocolError", "LocalProtocolError", "ProtocolError", "NetworkError",
    "DecodingError", "UnsupportedProtocol", "ProxyError", "HTTPStatusError", "OSError",
}
CHECKS = {
    "summary_matches", "both_callers_observed", "unique_probe_ids", "diagnostics_complete",
    "checkpoint_writes_succeeded", "checkpoint_complete", "checkpoint_metadata_matches",
    "checkpoint_requests_match", "checkpoint_summary_matches", "checkpoint_phases_match",
    "stable_windows_observed", "both_callers_reach_finish", "all_requests_complete",
    "all_completed_outputs_correct",
}
PHASES = (
    "stable", "promotion_requested", "promotion_converged", "switchback_requested",
    "switchback_converged", "finished",
)


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Ambiguous incident JSON.")
            result[key] = value
        return result

    def reject(_value):
        raise ValueError("Non-finite incident JSON.")

    result = json.loads(raw, object_pairs_hook=unique, parse_constant=reject)
    json.dumps(result, allow_nan=False)
    return result


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("Invalid incident timing.")
    return value


def archive_inputs(raw, metadata, *, expected=PIN):
    """Tests may supply synthetic pins; the CLI always uses the fixed incident PIN."""
    if (
        len(raw) > MAX_ARCHIVE or len(raw) != expected["size"]
        or hashlib.sha256(raw).hexdigest() != expected["sha256"]
        or type(metadata.get("id")) is not int or metadata["id"] != expected["artifact_id"]
        or metadata.get("size_in_bytes") != expected["size"]
        or metadata.get("digest") != "sha256:" + expected["sha256"]
        or metadata.get("expired") is not False
        or metadata.get("workflow_run", {}).get("id") != expected["run_id"]
        or metadata["workflow_run"].get("head_sha") != expected["source_revision"]
    ):
        raise ValueError("Pinned artifact did not match.")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        names = [m.filename for m in members]
        if (
            len(members) > MAX_MEMBERS or len(names) != len(set(names))
            or sum(m.file_size for m in members) > MAX_TOTAL
            or any(m.file_size > MAX_MEMBER or m.flag_bits & 1 for m in members)
            or any(
                "\\" in name or name.startswith("/")
                or ".." in PurePosixPath(name).parts
                for name in names
            )
        ):
            raise ValueError("Unsupported archive inventory.")
        if archive.testzip() is not None:
            raise ValueError("Archive CRC check failed.")
        selected = {}
        for suffix in (CALLER, CHECKPOINT):
            found = [m for m in members if m.filename == suffix or m.filename.endswith("/" + suffix)]
            if len(found) != 1 or found[0].is_dir():
                raise ValueError("Missing or ambiguous incident input.")
            selected[suffix] = archive.read(found[0])
    return selected, {
        "archive_sha256": expected["sha256"], "archive_bytes": len(raw),
        "member_count": len(members), "crc_checked": True,
        "selected_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in selected.items()},
    }


def safe_events(diagnostic):
    result = []
    records = diagnostic.get("events", [])
    if not isinstance(records, list) or len(records) > 64:
        raise ValueError("Invalid bounded caller events.")
    for event in records:
        if event.get("event") not in EVENTS:
            continue
        row = {"event": event["event"], "elapsed_ms": number(event["elapsed_ms"])}
        if event.get("exception_type") in ERRORS:
            row["exception_type"] = event["exception_type"]
        result.append(row)
    return result


def summarize(selected, receipt, gate):
    caller = strict_json(selected[CALLER])
    if (
        caller.get("schema_version") != 1 or caller.get("scenario") != "promotion"
        or caller.get("caller_loops") != 2 or caller.get("request_timeout_seconds") != 1.0
        or caller.get("probed_case_ids") != ["holdout-source-01-ar", "holdout-source-01-en"]
    ):
        raise ValueError("Unexpected incident workload.")
    phases = caller["phase_elapsed_seconds"]
    if tuple(phases) != PHASES:
        raise ValueError("Unexpected incident phases.")
    stamps = [number(v) for v in phases.values()]
    if stamps != sorted(stamps):
        raise ValueError("Out-of-order incident phases.")
    pairs = caller["samples"]
    if not isinstance(pairs, list) or not 0 < len(pairs) <= 1000:
        raise ValueError("Unexpected incident pair count.")
    outcomes, languages, failures = Counter(), {}, []
    for pair in pairs:
        worker = pair["worker"]
        if type(worker) is not int or worker not in (1, 2) or len(pair["requests"]) != 2:
            raise ValueError("Unexpected caller pair.")
        for row in pair["requests"]:
            language = row["language"]
            outcome = row["outcome"]
            if language not in ("en", "ar") or outcome not in ("completed", "client_timeout"):
                raise ValueError("Unexpected incident outcome.")
            if type(row["exact_match"]) is not bool:
                raise ValueError("Invalid exact-match flag.")
            start, end = number(row["started_seconds"]), number(row["completed_seconds"])
            if end < start:
                raise ValueError("Reversed request timing.")
            outcomes[outcome] += 1
            counts = languages.setdefault(language, {"attempted": 0, "completed": 0, "matched": 0})
            counts["attempted"] += 1
            counts["completed"] += outcome == "completed"
            counts["matched"] += outcome == "completed" and row["exact_match"]
            if outcome != "completed" or not row["exact_match"]:
                diagnostic = row["diagnostic"]
                probe = diagnostic["probe_id"]
                if type(diagnostic.get("events_dropped")) is not int or diagnostic["events_dropped"] < 0:
                    raise ValueError("Invalid dropped-event count.")
                if not isinstance(probe, str) or not HEX.fullmatch(probe):
                    raise ValueError("Invalid probe identity.")
                window = (
                    "baseline" if start < phases["promotion_requested"] else
                    "promotion" if start < phases["promotion_converged"] else
                    "promoted" if start < phases["switchback_requested"] else
                    "switchback" if start < phases["switchback_converged"] else "restored"
                )
                failures.append({
                    "language": language, "case_id": "holdout-source-01-" + language,
                    "worker": worker, "probe_id": probe, "outcome": outcome,
                    "exact_match": row["exact_match"], "started_seconds": start,
                    "completed_seconds": end, "duration_ms_from_rounded_timestamps": round((end - start) * 1000, 3),
                    "window_by_request_start": window,
                    "pair_ended_before_or_at_promotion_request": number(pair["completed_seconds"]) <= phases["promotion_requested"],
                    "events_dropped": diagnostic["events_dropped"],
                    "caller_events": safe_events(diagnostic),
                })
    if dict(outcomes) != caller["summary"]["request_outcomes"] or len(failures) != 1:
        raise ValueError("Incident summary did not match the single failure.")
    if (
        gate.get("decision") != "block"
        or gate.get("input_sha256") != receipt["selected_sha256"]
        or gate.get("computed_summary") != caller["summary"]
        or gate.get("request_count") != sum(outcomes.values())
        or gate.get("by_language") != languages
        or set(gate.get("checks", {})) != CHECKS
        or any(type(v) is not bool for v in gate["checks"].values())
        or gate["checks"]["all_requests_complete"] is not False
    ):
        raise ValueError("Original-source gate replay disagreed.")
    return {
        "schema_version": 1, "scope": "Pinned original synthetic incident; offline audit, not a new serving run",
        "original_run_id": PIN["run_id"], "original_source_revision": PIN["source_revision"],
        **receipt, "original_source_gate_replayed": True,
        "original_gate_decision": "block", "expected_gate_exit": 1,
        "failed_gate_checks": sorted(k for k, v in gate["checks"].items() if not v),
        "request_count": sum(outcomes.values()), "request_outcomes": dict(outcomes),
        "by_language": languages, "failure": failures[0],
        "server_correlation_performed": False, "root_cause_established": False,
        "limits": "Caller trace only; no server/packet cause, model quality, GPU or private-staging acceptance.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "report"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args(argv)
    try:
        with args.archive.open("rb") as stream:
            raw = stream.read(MAX_ARCHIVE + 1)
        selected, receipt = archive_inputs(raw, strict_json(args.metadata.read_bytes()))
        if args.mode == "prepare":
            args.destination.mkdir(mode=0o700, parents=False, exist_ok=False)
            for name, data in selected.items():
                target = args.destination / name
                target.parent.mkdir(mode=0o700, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(data)
        else:
            print(json.dumps(summarize(selected, receipt, strict_json(args.destination.read_bytes())),
                             indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError,
            RecursionError, zipfile.BadZipFile, RuntimeError, OverflowError):
        parser.exit(2, "Retained incident could not be verified.\n")


if __name__ == "__main__":
    main()
