"""Capture a consistent SQLite snapshot with explicit publication durability limits."""

import argparse
from contextlib import closing
from hashlib import file_digest
import json
import math
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
from time import monotonic

from rehearsal.staging_checks import snapshot_restore


class BackupPublicationUnconfirmed(OSError):
    """The exclusive destination exists, but directory sync was not confirmed."""


def sync_parent(directory: Path) -> str:
    # Python's POSIX directory-open/fsync path is not implemented on Windows.
    # Do not turn that omission into a durability claim.
    if os.name == "nt":
        return "not-supported-by-this-implementation"
    directory_fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return "completed"


def copy_timeout_seconds(value) -> float:
    """Validate the cooperative copy budget before opening any database."""
    try:
        seconds = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Copy timeout must be finite and greater than zero, at most 300 seconds.") from None
    if isinstance(value, bool) or not math.isfinite(seconds) or not 0 < seconds <= 300:
        raise ValueError("Copy timeout must be finite and greater than zero, at most 300 seconds.")
    return seconds


def backup_state(source: Path, destination: Path, *, copy_timeout: float = 30.0) -> dict:
    copy_timeout = copy_timeout_seconds(copy_timeout)
    source = source.resolve(strict=True)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Destination already exists.")
    directory = destination.parent.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix=".gateway-backup-", dir=directory) as temp:
        candidate = Path(temp) / "snapshot.sqlite"
        fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        copy_started = monotonic()
        copy_deadline = copy_started + copy_timeout
        def check_copy_budget(_status=0, _remaining=0, _total=0):
            if monotonic() >= copy_deadline:
                raise TimeoutError("Snapshot copy exceeded its cooperative time budget.")
        # Connection timeout alone does not stop Connection.backup's BUSY/LOCKED retries.
        # Avoid an extra SQLite busy wait; observe the budget between bounded page steps.
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=0)) as live, closing(
            sqlite3.connect(candidate, timeout=0)
        ) as replica:
            check_copy_budget()
            live.backup(replica, pages=256, progress=check_copy_budget, sleep=min(0.05, copy_timeout))
            check_copy_budget()
        copy_elapsed = monotonic() - copy_started
        result = snapshot_restore(candidate)
        if not all(result[name] for name in ("integrity_ok", "foreign_keys_ok", "release_state_preserved")):
            raise ValueError("Backup failed isolated restore validation.")
        # A writable handle is required by Windows' file-flush path. r+b does not truncate.
        with candidate.open("r+b") as stream:
            summary = {**result, "sha256": file_digest(stream, "sha256").hexdigest()}
            stream.flush()
            os.fsync(stream.fileno())
        posix_mode = format(stat.S_IMODE(candidate.stat().st_mode), "04o") if os.name == "posix" else None
        os.link(candidate, destination)  # Atomic no-overwrite publication on supported local filesystems.
        try:
            directory_sync = sync_parent(directory)
        except OSError as error:
            # Preserve the published snapshot for reconciliation, never overwrite/remove it.
            raise BackupPublicationUnconfirmed("Backup published; directory sync is unconfirmed.") from error
        summary.update(
            schema_version=1, scope="local-sqlite-snapshot-and-no-overwrite-publication",
            snapshot_copy=dict(timeout_seconds=copy_timeout, elapsed_seconds=copy_elapsed,
                               scope="sqlite-backup-progress", hard_wall_clock_bound=False),
            publication=dict(method="exclusive-hard-link", file_sync="completed",
                             directory_sync=directory_sync, power_loss_tested=False),
            permissions=dict(scope="posix-mode-bits" if os.name == "posix" else "inherited-windows-acl",
                             posix_mode=posix_mode,
                             windows_acl_verified=False),
        )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--copy-timeout-seconds", type=copy_timeout_seconds, default=30.0,
                        help="Cooperative SQLite copy budget in seconds (0 < value <= 300; default 30). "
                             "Excludes restore validation, file flush and publication; not a hard I/O deadline.")
    args = parser.parse_args()
    try:
        print(json.dumps(backup_state(args.source, args.destination, copy_timeout=args.copy_timeout_seconds), indent=2))
    except BackupPublicationUnconfirmed:
        parser.exit(3, "Backup destination was published, but directory sync is unconfirmed. "
                    "Inspect the existing snapshot before retrying.\n")
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"Backup did not complete ({type(error).__name__}). "
                    "Inspect the destination, state integrity and permissions before retrying.\n")


if __name__ == "__main__":
    main()
