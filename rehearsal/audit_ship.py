"""Write contiguous audit batches to an independent mounted archive."""

import argparse
import asyncio
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace

import httpx

from rehearsal.audit_export import run


NAME = re.compile(r"^audit-([0-9]{20})-([0-9]{20})\.json$")


def archive_cursor(directory):
    ranges = sorted((int(match[1]), int(match[2])) for path in directory.iterdir()
                    if (match := NAME.fullmatch(path.name)))
    cursor = 0
    for start, end in ranges:
        if start != cursor + 1 or end < start:
            raise ValueError("The approved audit archive contains a gap or overlap.")
        cursor = end
    return cursor


def archive_batch(directory, previous, batch):
    events = batch["events"]
    if not events:
        return None
    latest = batch["cursor"]
    if [item["generation"] for item in events] != list(range(previous + 1, latest + 1)):
        raise ValueError("Refusing to publish an incomplete audit batch.")
    event_payload = json.dumps(events, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    envelope = {"schema_version": 1, "first": previous + 1, "last": latest,
                "events_sha256": sha256(event_payload).hexdigest(), "events": events}
    target = directory / f"audit-{previous + 1:020d}-{latest:020d}.json"
    with tempfile.NamedTemporaryFile(dir=directory, prefix=".audit-", delete=False) as temp:
        path = Path(temp.name)
        try:
            temp.write(json.dumps(envelope, separators=(",", ":"), allow_nan=False).encode())
            temp.flush()
            os.fsync(temp.fileno())
            os.link(path, target)
        finally:
            path.unlink(missing_ok=True)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"first": envelope["first"], "last": latest, "events_sha256": envelope["events_sha256"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    try:
        if not args.archive.is_dir():
            raise ValueError("Mount the approved independent audit destination before starting.")
        lock_path = args.archive / ".audit-lock"
        descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            previous = archive_cursor(args.archive)
            batch = asyncio.run(run(SimpleNamespace(origin=args.origin, after=previous, pages=10)))
            receipt = archive_batch(args.archive, previous, batch)
    except (OSError, ValueError, KeyError, TypeError, httpx.HTTPError) as error:
        parser.exit(2, f"Audit shipping failed ({type(error).__name__}).\n")
    print(json.dumps(receipt or {"last": previous, "new_events": 0}))


if __name__ == "__main__":
    main()
