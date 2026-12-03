"""Measure staging identity and a non-destructive SQLite restore."""

import argparse
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from uuid import uuid4

import httpx

from platform_local.benchmark import FIXTURES
from platform_local.production_evidence import Deployment, GitSHA, TABLES
from platform_local.vllm_backend import validated_origin
from pydantic import TypeAdapter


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
    return {
        "upstream_ready": healthy.is_success and healthy.json().get("status") == "upstream-healthy",
        "application_identity_served": app_result.is_success and bool(app_result.json().get("result")),
        "operator_identity_can_read_release": ops_result.is_success and bool(ops_result.json().get("active")),
        "anonymous_denied": anonymous.status_code in (401, 403),
        "invalid_identity_denied": bad.status_code in (401, 403),
        "application_release_denied": app_release.status_code in (401, 403),
        "operator_inference_denied": ops_inference.status_code in (401, 403),
    }


def snapshot_restore(source: Path) -> dict:
    """Restore a consistent copy into a separate directory and inspect structural invariants."""
    source_uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    with tempfile.TemporaryDirectory(prefix="gateway-restore-") as folder:
        backup_path = Path(folder) / "backup.sqlite"
        restored_path = Path(folder) / "restored.sqlite"
        with closing(sqlite3.connect(source_uri, uri=True, timeout=3)) as live, closing(
            sqlite3.connect(backup_path)
        ) as backup:
            live.backup(backup, pages=256)
        with closing(sqlite3.connect(backup_path)) as backup, closing(sqlite3.connect(restored_path)) as replica:
            backup.backup(replica)
            integrity = replica.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            foreign_keys = not replica.execute("PRAGMA foreign_key_check").fetchmany(1)
            counts = {
                table: replica.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in TABLES
            }
            saved = backup.execute("SELECT generation, active, previous FROM release_state WHERE id = 1").fetchone()
            restored = replica.execute("SELECT generation, active, previous FROM release_state WHERE id = 1").fetchone()
    return {
        "integrity_ok": integrity, "foreign_keys_ok": foreign_keys, "release_state_preserved": restored is not None and restored == saved,
        "generation": restored[0] if restored else None, "table_counts": counts,
    }


async def execute(args) -> dict:
    git_revision = TypeAdapter(GitSHA).validate_python(args.revision)
    deployment = TypeAdapter(Deployment).validate_python(args.deployment)
    origin = validated_origin(args.origin)
    if not args.fixture and not origin.startswith("https://"):
        raise ValueError("Staging evidence requires an approved HTTPS origin.")
    async with httpx.AsyncClient(base_url=origin, trust_env=False, timeout=15) as client:
        identity = await check_identity(
            client, os.environ.get("LOCAL_GATEWAY_TOKEN", ""), os.environ.get("LOCAL_RELEASE_TOKEN", ""),
        )
    restore = await asyncio.to_thread(snapshot_restore, args.state_db)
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
