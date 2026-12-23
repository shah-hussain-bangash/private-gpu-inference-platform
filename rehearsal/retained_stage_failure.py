"""Inspect one saved failed Kubernetes rehearsal; never starts serving."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import zipfile

from rehearsal.retained_timeout import MAX_ARCHIVE, MAX_MEMBER, MAX_MEMBERS, MAX_TOTAL, strict_json


PIN = {
    "artifact_id": 17632823681, "run_id": 51264095554,
    "source_revision": "5c5739838e9a010374894c6ef940fca0a637115e",
    "tested_merge_revision": "616b19538ee4395b811a9cbb3b24da044e36644d",
    "size": 26105,
    "sha256": "cf27ed922f0a4f38fa9e88e1c659be9ee3607331535536b3da8ef77d636fdf4b",
}
STAGES = (
    "stable", "candidate", "rollback", "isolated-candidate", "isolated-stable",
    "promotion-preflight", "promotion-live", "promotion-restored",
    "stream-promotion", "stream-switchback", "after-retirement", "fault-candidate-preflight",
    "before-pod-loss", "after-pod-loss", "live-loss-baseline", "live-loss-recovered",
    "replicated-loss-recovered",
)
NEGATIVE_CONTROLS = {"candidate", "isolated-candidate"}
OUTCOMES = {
    "completed", "client_timeout", "transport_or_protocol_error", "incomplete_stream",
    "empty_output", "unexpected_event", "backend_failure", "generation_timeout",
} | {f"http_{status}" for status in range(100, 600)}


def audit_archive(raw, metadata, replay, *, expected=PIN):
    """Tests may use synthetic pins/replayers; the CLI has no pin override."""
    if (
        len(raw) > MAX_ARCHIVE or len(raw) != expected["size"]
        or hashlib.sha256(raw).hexdigest() != expected["sha256"]
        or metadata.get("id") != expected["artifact_id"]
        or metadata.get("size_in_bytes") != expected["size"]
        or metadata.get("digest") != "sha256:" + expected["sha256"]
        or metadata.get("expired") is not False
        or metadata.get("workflow_run", {}).get("id") != expected["run_id"]
        or metadata["workflow_run"].get("head_sha") != expected["source_revision"]
    ):
        raise ValueError("Pinned failure artifact did not match.")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        names = [m.filename for m in members]
        if (
            len(members) > MAX_MEMBERS or len(names) != len(set(names))
            or sum(m.file_size for m in members) > MAX_TOTAL
            or any(m.file_size > MAX_MEMBER or m.flag_bits & 1 for m in members)
            or any("\\" in n or n.startswith("/") or ".." in PurePosixPath(n).parts for n in names)
        ):
            raise ValueError("Unsupported failure archive inventory.")
        if archive.testzip() is not None:
            raise ValueError("Failure archive CRC check failed.")
        observations = []
        for stage in STAGES:
            suffix = f"release-{stage}.json"
            found = [m for m in members if m.filename == suffix or m.filename.endswith("/" + suffix)]
            if len(found) > 1:
                raise ValueError("Ambiguous saved release observation.")
            if not found:
                continue
            data = archive.read(found[0])
            wrapper = strict_json(data)
            if wrapper.get("stage") != stage or wrapper.get("unauthenticated_http_status") != 401:
                raise ValueError("Unexpected saved observation contract.")
            report, saved = wrapper["report"], wrapper["gate"]
            if report.get("git_revision") != expected["tested_merge_revision"]:
                raise ValueError("Wrong saved tested revision.")
            report_bytes = (json.dumps(report, ensure_ascii=False, allow_nan=False) + "\n").encode()
            exit_code, result = replay(stage, report_bytes)
            replayed = dict(result)
            digest = replayed.pop("input_report_sha256", None)
            if (
                exit_code not in (0, 1) or digest != hashlib.sha256(report_bytes).hexdigest()
                or replayed != saved or saved.get("decision") not in ("allow", "block")
                or exit_code != int(saved["decision"] == "block")
            ):
                raise ValueError("Saved and original-source replay gates disagree.")
            failures, outcomes = [], Counter()
            rows = report["cases"]
            if not isinstance(rows, list) or len(rows) > 128:
                raise ValueError("Invalid saved case inventory.")
            for row in rows:
                language, category = row["language"], row["category"]
                case_id, outcome = row["id"], row["outcome"]
                if (
                    language not in ("en", "ar") or category not in ("extraction", "citation", "abstention")
                    or not isinstance(case_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,100}", case_id)
                    or not case_id.endswith("-" + language) or outcome not in OUTCOMES
                    or type(row["exact_match"]) is not bool
                ):
                    raise ValueError("Invalid saved case outcome.")
                outcomes[outcome] += 1
                if outcome != "completed" or not row["exact_match"]:
                    failures.append({
                        "case_id": case_id, "language": language, "category": category,
                        "outcome": outcome, "exact_match": row["exact_match"],
                    })
            by_language = {}
            for language in ("en", "ar"):
                tally = saved["by_language"][language]
                if any(type(tally[k]) is not int or tally[k] < 0 for k in ("attempted", "completed", "matched")):
                    raise ValueError("Invalid saved language counts.")
                by_language[language] = {k: tally[k] for k in ("attempted", "completed", "matched")}
            expected_decision = "block" if stage in NEGATIVE_CONTROLS else "allow"
            observations.append({
                "stage": stage, "expected_decision": expected_decision,
                "saved_decision": saved["decision"], "replayed_decision": result["decision"],
                "replayed_exit": exit_code, "unexpected_decision": saved["decision"] != expected_decision,
                "by_language": by_language, "request_outcomes": dict(outcomes), "failed_cases": failures,
                "saved_wrapper_sha256": hashlib.sha256(data).hexdigest(),
                "replayed_report_sha256": digest,
            })
    if not observations:
        raise ValueError("No saved release observations available.")
    unexpected = [row["stage"] for row in observations if row["unexpected_decision"]]
    return {
        "schema_version": 1, "scope": "Offline saved release gates; not a Kubernetes rerun or causal diagnosis",
        "original_run_id": expected["run_id"], "original_source_revision": expected["source_revision"],
        "original_tested_merge_revision": expected["tested_merge_revision"],
        "archive_sha256": expected["sha256"], "archive_bytes": len(raw),
        "archive_members": len(members), "archive_crc_checked": True,
        "original_source_gate_replay": True, "saved_release_observations": observations,
        "unexpected_gate_stages": unexpected,
        "localization": "unexpected_saved_gate" if unexpected else "not_localized_by_saved_gates",
        "original_workflow_failure_overridden": False, "root_cause_established": False,
        "limits": "No new requests. Missing later files do not identify a cause. Generic client_timeout has no transport subtype or timing unless separately recorded.",
    }


def original_gate_replayer(source_dir, directory):
    def replay(stage, report_bytes):
        path = directory / f"report-{stage}.json"
        with path.open("xb") as stream:
            stream.write(report_bytes)
        completed = subprocess.run(
            [sys.executable, "-m", "rehearsal.release_gate", str(path),
             "--dataset", "bilingual-holdout-v1", "--revision", PIN["tested_merge_revision"],
             "--environment", "protocol-fixture", "--max-output-tokens", "16",
             "--minimum-english", "1", "--minimum-arabic", "1"],
            cwd=source_dir, capture_output=True, timeout=15, check=False,
        )
        if completed.returncode not in (0, 1) or len(completed.stdout) > 131072:
            raise ValueError("Original-source gate did not return a valid decision.")
        return completed.returncode, strict_json(completed.stdout)
    return replay


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("original_source", type=Path)
    args = parser.parse_args(argv)
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=args.original_source,
            capture_output=True, timeout=5, check=True,
        ).stdout.decode("ascii").strip()
        if revision != PIN["source_revision"]:
            raise ValueError("Original checkout revision did not match.")
        with args.archive.open("rb") as stream:
            raw = stream.read(MAX_ARCHIVE + 1)
        with tempfile.TemporaryDirectory(prefix="retained-stage-") as temporary:
            report = audit_archive(
                raw, strict_json(args.metadata.read_bytes()),
                original_gate_replayer(args.original_source.resolve(), Path(temporary)),
            )
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RuntimeError,
            RecursionError, zipfile.BadZipFile, subprocess.SubprocessError):
        parser.exit(2, "Saved Kubernetes failure could not be verified.\n")


if __name__ == "__main__":
    main()
