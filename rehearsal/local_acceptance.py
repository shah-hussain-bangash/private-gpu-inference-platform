"""Run local synthetic bilingual, release, citation and process-recovery checks.

This command uses only disposable loopback processes and never authorizes staging.
"""

import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import json
import subprocess

from rehearsal.loopback import git_revision, rehearse as recovery_rehearsal, verified
from rehearsal.managed_loopback import rehearse as release_rehearsal
from rehearsal.structured_citation_replay import replay_structured


def source_fingerprint(root=None):
    """Identify tracked and new source bytes, including an uncommitted checkout."""
    from pathlib import Path
    base = Path.cwd() if root is None else Path(root).resolve()
    files = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=base)
    digest = sha256()
    for raw in sorted(set(files.split(b"\0")) - {b""}):
        path = base / raw.decode()
        if path.is_file():
            digest.update(raw + b"\0" + sha256(path.read_bytes()).digest())
    return digest.hexdigest()


async def run():
    revision, revision_source = git_revision()
    fingerprint = source_fingerprint()
    releases = await release_rehearsal()
    recovery = await recovery_rehearsal(revision, revision_source)
    citations = replay_structured()
    passed = verified(recovery) and all(row["matched"] for row in citations["cases"])
    return {
        "schema_version": 1,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "environment": "local-loopback-only",
        "provenance": "synthetic-protocol-fixtures-no-real-model-no-gpu-inference",
        "git_revision": revision, "revision_source": revision_source,
        "source_sha256": fingerprint,
        "source_unchanged_during_run": fingerprint == source_fingerprint(),
        "passed": passed,
        "bilingual_release": releases,
        "process_failure_recovery": recovery,
        "structured_citations": citations,
        "real_model": {"status": "not-run", "reason": "Requires a separately started local model endpoint."},
        "live_staging_acceptance": {"status": "pending", "reason": "No private staging environment is configured."},
    }


def main():
    report = asyncio.run(run())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(not report["passed"] or not report["source_unchanged_during_run"])


if __name__ == "__main__":
    raise SystemExit(main())
