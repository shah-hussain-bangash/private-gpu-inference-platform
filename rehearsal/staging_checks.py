"""Measure staging identity and a non-destructive SQLite restore."""

import argparse
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from time import monotonic
from uuid import uuid4

import httpx

from platform_local.benchmark import FIXTURES
from platform_local.production_evidence import Deployment, GitSHA, TABLES
from platform_local.vllm_backend import validated_origin
from pydantic import TypeAdapter
from rehearsal.evidence_json import strict_loads
from rehearsal.sqlite_copy_budget import copy_timeout_seconds
from rehearsal.sqlite_restore_integrity import compare_restore


def _nonblank_text(value) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _single_header(response: httpx.Response, name: str):
    values = response.headers.get_list(name)
    return values[0] if len(values) == 1 else None


def _successful_object(response: httpx.Response):
    content_type = _single_header(response, "Content-Type")
    if (response.status_code != 200 or not isinstance(content_type, str)
            or content_type.split(";", 1)[0].strip().lower() != "application/json"):
        return None
    try:
        value = strict_loads(response.content.decode("utf-8"))
    except ValueError:
        return None
    return value if isinstance(value, dict) and "error" not in value else None


def _application_observed(response: httpx.Response, body: dict) -> bool:
    request_id = _single_header(response, "X-Request-ID")
    revision = _single_header(response, "X-Model-Revision")
    # local-test is a compatibility alias; the returned public model name may differ.
    return (_nonblank_text(body.get("result")) and _nonblank_text(body.get("model"))
            and _nonblank_text(body.get("request_id")) and _nonblank_text(request_id)
            and body["request_id"] == request_id and _nonblank_text(revision))


async def check_identity(client: httpx.AsyncClient, application: str, operator: str) -> dict:
    if not application or not operator or application == operator:
        raise ValueError("Supply separate application and release-operator credentials.")
    _, prompt, _ = FIXTURES[0]
    payload = {"model": "local-test", "messages": [{"role": "user", "content": prompt}], "max_tokens": 16}
    app_auth = {"Authorization": f"Bearer {application}"}
    ops_auth = {"Authorization": f"Bearer {operator}"}
    invalid = {"Authorization": f"Bearer {uuid4().hex}"}
    path = "/v1/chat/completions"

    healthy = await client.get("/readyz")
    app_result = await client.post(path, headers=app_auth, json=payload)
    ops_result = await client.get("/internal/releases", headers=ops_auth)
    anonymous = await client.post(path, json=payload)
    bad = await client.post(path, headers=invalid, json=payload)
    app_release = await client.get("/internal/releases", headers=app_auth)
    ops_inference = await client.post(path, headers=ops_auth, json=payload)
    ready_body = _successful_object(healthy) or {}
    app_body = _successful_object(app_result) or {}
    ops_body = _successful_object(ops_result) or {}
    return {
        "upstream_ready": ready_body.get("status") == "upstream-healthy",
        "application_identity_served": _application_observed(app_result, app_body),
        "operator_identity_can_read_release": (_nonblank_text(ops_body.get("active"))
                                               and type(ops_body.get("generation")) is int
                                               and ops_body["generation"] >= 0),
        "anonymous_denied": anonymous.status_code in (401, 403),
        "invalid_identity_denied": bad.status_code in (401, 403),
        "application_release_denied": app_release.status_code in (401, 403),
        "operator_inference_denied": ops_inference.status_code in (401, 403),
    }


def snapshot_restore(source: Path, *, copy_timeout: float = 30.0) -> dict:
    """Restore into an isolated directory; one cooperative budget covers both copies."""
    copy_timeout = copy_timeout_seconds(copy_timeout)
    source_uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    with tempfile.TemporaryDirectory(prefix="gateway-restore-") as folder:
        backup_path = Path(folder) / "backup.sqlite"
        restored_path = Path(folder) / "restored.sqlite"
        copy_started = monotonic()
        copy_deadline = copy_started + copy_timeout
        def check_copy_budget(_status=0, _remaining=0, _total=0):
            if monotonic() >= copy_deadline:
                raise TimeoutError("Restore copies exceeded their cooperative time budget.")
        with closing(sqlite3.connect(source_uri, uri=True, timeout=0)) as live, closing(
            sqlite3.connect(backup_path, timeout=0)
        ) as backup:
            check_copy_budget()
            live.backup(backup, pages=256, progress=check_copy_budget, sleep=min(0.05, copy_timeout))
            check_copy_budget()
        with closing(sqlite3.connect(backup_path, timeout=0)) as backup, closing(
            sqlite3.connect(restored_path, timeout=0)
        ) as replica:
            check_copy_budget()
            backup.backup(replica, pages=256, progress=check_copy_budget, sleep=min(0.05, copy_timeout))
            check_copy_budget()
            copy_elapsed = monotonic() - copy_started
            integrity = replica.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            foreign_keys = not replica.execute("PRAGMA foreign_key_check").fetchmany(1)
            counts = {
                table: replica.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in TABLES
            }
            saved = backup.execute("SELECT generation, active, previous FROM release_state WHERE id = 1").fetchone()
            restored = replica.execute("SELECT generation, active, previous FROM release_state WHERE id = 1").fetchone()
            content = compare_restore(backup, replica)
    return {
        # Keep the legacy gate conservative for existing publisher/collector consumers.
        "integrity_ok": integrity, "foreign_keys_ok": foreign_keys,
        "release_state_preserved": restored is not None and restored == saved
                                   and all(content[name] for name in
                                           ("schema_preserved", "logical_content_preserved", "sequences_preserved")),
        **content,
        "generation": restored[0] if restored else None, "table_counts": counts,
        "restore_copy": {"timeout_seconds": copy_timeout, "elapsed_seconds": copy_elapsed,
                         "scope": "sqlite-backup-progress-two-copies", "copy_stages": 2,
                         "hard_wall_clock_bound": False},
    }


async def execute(args) -> dict:
    restore_copy_timeout = copy_timeout_seconds(getattr(args, "restore_copy_timeout", 30.0))
    git_revision = TypeAdapter(GitSHA).validate_python(args.revision)
    deployment = TypeAdapter(Deployment).validate_python(args.deployment)
    origin = validated_origin(args.origin)
    if not args.fixture and not origin.startswith("https://"):
        raise ValueError("Staging evidence requires an approved HTTPS origin.")
    async with httpx.AsyncClient(base_url=origin, trust_env=False, timeout=15) as client:
        identity = await check_identity(
            client, os.environ.get("LOCAL_GATEWAY_TOKEN", ""), os.environ.get("LOCAL_RELEASE_TOKEN", ""),
        )
    restore = await asyncio.to_thread(snapshot_restore, args.state_db, copy_timeout=restore_copy_timeout)
    return {
        "schema_version": 1, "deployment": deployment, "git_revision": git_revision,
        "environment": "cpu-fixture" if args.fixture else "operator-approved-staging",
        "identity": identity, "restore": restore,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--deployment", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--state-db", required=True, type=Path)
    parser.add_argument("--fixture", action="store_true")
    parser.add_argument("--restore-copy-timeout-seconds", dest="restore_copy_timeout",
                        type=copy_timeout_seconds, default=30.0,
                        help="One cooperative budget for both SQLite restore copies (0 < value <= 300; default 30). "
                             "Excludes identity/SQL checks and OS stalls; not a hard command deadline.")
    args = parser.parse_args()
    try:
        result = asyncio.run(execute(args))
    except (OSError, ValueError, sqlite3.Error, httpx.HTTPError) as error:
        parser.exit(2, f"Staging checks could not complete ({type(error).__name__}). Check credentials, HTTPS origin, and database path.\n")
    print(json.dumps(result, indent=2))
    return int(not all(result["identity"].values()) or not all(
        result["restore"][name] for name in ("integrity_ok", "foreign_keys_ok", "release_state_preserved")
    ))


if __name__ == "__main__":
    raise SystemExit(main())
