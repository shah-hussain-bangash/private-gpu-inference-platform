"""Capture a consistent SQLite backup without overwriting existing backups."""

import argparse
from contextlib import closing
from hashlib import file_digest
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from rehearsal.staging_checks import snapshot_restore


def backup_state(source: Path, destination: Path) -> dict:
    source = source.resolve(strict=True)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Destination already exists.")
    directory = destination.parent.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix=".gateway-backup-", dir=directory) as temp:
        candidate = Path(temp) / "snapshot.sqlite"
        fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=3)) as live, closing(
            sqlite3.connect(candidate, timeout=3)
        ) as replica:
            live.backup(replica, pages=256)
        result = snapshot_restore(candidate)
        if not all(result[name] for name in ("integrity_ok", "foreign_keys_ok", "release_state_preserved")):
            raise ValueError("Backup failed isolated restore validation.")
        with candidate.open("rb") as stream:
            summary = {**result, "sha256": file_digest(stream, "sha256").hexdigest()}
            os.fsync(stream.fileno())
        os.link(candidate, destination)
        directory_fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(backup_state(args.source, args.destination), indent=2))
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"Backup could not be published ({type(error).__name__}). Check state integrity, destination and permissions.\n")


if __name__ == "__main__":
    main()
