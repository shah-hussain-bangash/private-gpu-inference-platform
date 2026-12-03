"""Archive a PostgreSQL snapshot off-host and verify restoration in an empty target database."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from time import monotonic

from platform_local.production_evidence import TABLES


def connection(service):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", service):
        raise ValueError("Use a named libpq service from the restricted service file.")
    return "service=" + service + " sslmode=verify-full connect_timeout=5"


def command(tool, args, service):
    dsn = connection(service)
    env = {key: value for key, value in os.environ.items() if not key.startswith("PG")}
    env.update(PGSERVICEFILE=os.environ["PGSERVICEFILE"])
    return subprocess.run([tool, "--dbname=" + dsn, *args], env=env, check=True, capture_output=True, timeout=900).stdout


def database_identity(service):
    return command("psql", ["-XAt", "-v", "ON_ERROR_STOP=1", "-c",
                            "SELECT json_build_array(inet_server_addr(),inet_server_port(),current_database())"],
                   service).strip()


def verify(source, target, destination):
    if database_identity(source) == database_identity(target):
        raise ValueError("Restore needs a separate target database.")
    source_tables = command("psql", ["-XAt", "-c",
                         "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"], target)
    if int(source_tables) != 0:
        raise ValueError("Restore into an empty dedicated target database.")
    start = monotonic()
    with tempfile.TemporaryDirectory(dir=destination.parent) as path:
        snapshot = Path(path) / "snapshot.dump"
        command("pg_dump", ["--format=custom", "--no-owner", "--no-privileges", "--file", str(snapshot)], source)
        snapshot.chmod(0o600)
        restore_start = monotonic()
        command("pg_restore", ["--no-owner", "--no-privileges", "--single-transaction", "--exit-on-error", str(snapshot)], target)
        check = "SELECT json_build_object('generation', (SELECT generation FROM release_state WHERE id=1)"
        check += "".join(f",'{table}',(SELECT count(*) FROM {table})" for table in TABLES) + ")"
        counts = json.loads(command("psql", ["-XAt", "-v", "ON_ERROR_STOP=1", "-c", check], target))
        if counts["generation"] is None or counts["release_state"] != 1:
            raise ValueError("Restored release state is missing or invalid.")
        with snapshot.open("rb") as content:
            digest = hashlib.file_digest(content, "sha256").hexdigest()
            os.fsync(content.fileno())
        os.link(snapshot, destination)
    return {"archive_sha256": digest, "restore_seconds": round(monotonic() - restore_start, 3),
            "elapsed_seconds": round(monotonic() - start, 3), "restored": counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-service", required=True)
    parser.add_argument("--restore-service", required=True)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.destination.exists():
            raise ValueError("Choose a new destination.")
        report = verify(args.source_service, args.restore_service, args.destination)
    except (KeyError, OSError, subprocess.SubprocessError, ValueError) as error:
        parser.exit(2, f"Restore verification did not complete ({type(error).__name__}). Verify service configuration and restore target.\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
