"""Optional independent SQLite ceiling for observed evidence holds; single-store scope."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import sqlite3
from time import time
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

from rehearsal.report_store import checked_output

ROOT = Path(__file__).resolve().parents[1]


def private_path(value):
    if not Path(value).is_absolute():
        raise ValueError("Use an absolute private evidence-fence path.")
    checked_output(value, ROOT)
    if Path(value).is_symlink():
        raise ValueError("Evidence fence must not be a leaf symlink.")
    return Path(value).resolve()


def binding_for(store_path):
    return sha256(os.fsencode(str(Path(store_path).resolve()))).hexdigest()


def generation_value(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("Invalid evidence-fence generation.")
    return value


class EvidenceFenceRef(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    path: str = Field(min_length=1, max_length=1024)

    @field_validator("path")
    @classmethod
    def check_path(cls, value):
        private_path(value)
        return value


class LocalEvidenceFence:
    def __init__(self, path, store_path):
        self.path = private_path(str(path))
        target = Path(store_path).resolve()
        if self.path == target or (self.path.exists() and target.exists() and self.path.samefile(target)):
            raise ValueError("Evidence fence must be separate from release state.")
        self.binding = binding_for(target)
        self.identifier = None
        self.ceiling()  # Existing provisioned journal required; never auto-create a missing hold.

    def connect(self, *, write=False):
        uri = self.path.as_uri() + ("?mode=rw" if write else "?mode=ro")
        db = sqlite3.connect(uri, uri=True, timeout=1, isolation_level=None)
        if write:
            db.execute("PRAGMA synchronous=FULL")
        return db

    def read(self, db):
        row = db.execute("SELECT schema_version, store_binding, blocked_through, fence_id FROM fence_state WHERE id=1").fetchone()
        if (row is None or type(row[0]) is not int or row[0] != 1 or row[1] != self.binding
                or type(row[2]) is not int or not -1 <= row[2] < 2**63):
            raise ValueError("Evidence fence does not match release state or its supported schema.")
        if (not isinstance(row[3], str) or not re.fullmatch(r"[a-f0-9]{32}", row[3])
                or self.identifier is not None and self.identifier != row[3]):
            raise ValueError("Evidence fence identity changed.")
        self.identifier = row[3]
        return row[2]

    def ceiling(self):
        with closing(self.connect()) as db:
            return self.read(db)

    def policy_binding(self):
        return dict(mode="single-local-SQLite-v1", journal_id=self.identifier)

    def assert_allowed(self, generation):
        if generation_value(generation) <= self.ceiling():
            raise ValueError("An independent evidence fence blocks this release generation.")

    def block(self, generation):
        generation_value(generation)
        with closing(self.connect(write=True)) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                self.read(db)
                db.execute("UPDATE fence_state SET blocked_through=MAX(blocked_through,?) WHERE id=1", (generation,))
                db.execute("INSERT OR IGNORE INTO fence_events(generation,observed_at) VALUES (?,?)", (generation, time()))
                ceiling = self.read(db)
                db.execute("COMMIT")
                return ceiling
            except BaseException:
                db.execute("ROLLBACK")
                raise


def initialize(path, store_path):
    destination = private_path(str(path))
    if destination == Path(store_path).resolve():
        raise ValueError("Evidence fence must be separate from release state.")
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    # Retain an incomplete owned file on failure for operator inspection, never reset/adopt it.
    with closing(sqlite3.connect(destination, timeout=1)) as db:
        db.execute("PRAGMA synchronous=FULL")
        db.executescript("""
            CREATE TABLE fence_state(id INTEGER PRIMARY KEY CHECK(id=1), schema_version INTEGER NOT NULL,
                store_binding TEXT NOT NULL, blocked_through INTEGER NOT NULL CHECK(blocked_through>=-1), fence_id TEXT NOT NULL);
            CREATE TABLE fence_events(generation INTEGER PRIMARY KEY CHECK(generation>=0), observed_at REAL NOT NULL);
        """)
        db.execute("INSERT INTO fence_state VALUES(1,1,?,-1,?)", (binding_for(store_path), uuid4().hex))
        db.commit()
    return LocalEvidenceFence(destination, store_path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("initialize", "inspect"))
    parser.add_argument("--path", type=Path, required=True)
    parser.add_argument("--release-state", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        fence = initialize(args.path, args.release_state) if args.action == "initialize" else LocalEvidenceFence(args.path, args.release_state)
        print(json.dumps(dict(schema_version=1, scope="single-local-SQLite-release-store", blocked_through=fence.ceiling())))
    except (OSError, ValueError, sqlite3.Error):
        print(json.dumps(dict(schema_version=1, error="evidence_fence_unavailable_or_invalid")))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
