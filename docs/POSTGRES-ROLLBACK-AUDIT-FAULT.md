# PostgreSQL rollback audit-write fault

This dedicated CI fixture extends the [SQLite rollback check](ROLLBACK-AUDIT-ATOMICITY.md) to the actual PostgreSQL adapter. It tests an audit-event insertion error while a live canary and approval exist, committed state observed through new connections, a corrected retry and stale-generation refusal. It changes no runtime or release criteria. Actual run results, tested source/merge revision and aggregate evidence are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Retained observation — 12 December 2026

[Enterprise CI run 48959089498](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48959089498) tested source `11d8de1c6477e9a7087dd40d10e63426686ebbdc` at merge checkout `57c8060d83a438cbae1acfd6ba9f37f970aaf977`. The dedicated command ran **two tests in 0.414 seconds, with no skips**. PostgreSQL reported version `160016` (16.16), TLS was observed and all six aggregate checks passed. The injected audit write raised SQLSTATE `P0001`, wrapped as `SharedStateUnavailable`; reopening preserved state/history, and retry persisted `stable` at generation 5 with approval/canary/previous cleared and exactly one rollback event. These are historical synthetic transaction results, not recovery timing or a new run on 14 December.

The [exact downloaded ZIP](../evidence/postgres-rollback-audit-48959089498.zip), [original JSONL bytes](../evidence/postgres-rollback-audit-48959089498.json) and [provenance/source hashes](../evidence/postgres-rollback-audit-48959089498.provenance.json) are now retained in Git, beyond Actions' seven-day artifact lifetime. ZIP SHA-256 `958cad115891d6082e15464d62eafa445f30c19d8ad22e7c44d1d539cb62403d` matches the uploader log; raw member SHA-256 is `058233d108b16a00fb768a98b82cd75b3d1480f8662c6fad81952b867c8ec0be`. Hash consistency is not independent execution authentication.

The same CI job's general suite ran 466 tests in 39.984 seconds with two skips (optional SDK and this dedicated database). The later dedicated command, rather than that skipped result, supplies PostgreSQL fault coverage. The job completed successfully, including cleanup assertions. Prior SQLite evidence and the local guard-only skip remain separate.

To verify retained bytes and aggregate consistency without starting a database, run from the repository root:

```python
import hashlib
import json
from pathlib import Path
import zipfile

root = Path("evidence")
archive = root / "postgres-rollback-audit-48959089498.zip"
assert hashlib.sha256(archive.read_bytes()).hexdigest() == "958cad115891d6082e15464d62eafa445f30c19d8ad22e7c44d1d539cb62403d"
with zipfile.ZipFile(archive) as retained:
    assert retained.namelist() == ["postgres-rollback-audit-fixture.jsonl"]
    raw = retained.read(retained.namelist()[0])
assert raw == (root / "postgres-rollback-audit-48959089498.json").read_bytes()
assert hashlib.sha256(raw).hexdigest() == "058233d108b16a00fb768a98b82cd75b3d1480f8662c6fad81952b867c8ec0be"
report = json.loads(raw)
assert report["passed"] is True and len(report["checks"]) == 6
assert all(value is True for value in report["checks"].values())
assert report["fault"] == {"application_exception": "SharedStateUnavailable", "driver_sqlstate": "P0001"}
assert report["final_state"] == {"generation": 5, "active": "stable", "previous": None, "approval": None, "canary": None}
print("Retained aggregate and bytes match; no database test was executed.")
```

## Isolation and execution procedure

The existing Enterprise staging rehearsal creates a **new** `gpuops_rollback_fault` database in its owned PostgreSQL 16 loopback container, separate from shared-gateway, restore and gateway-crash fixture databases. A failed `createdb` stops the step; it never adopts an existing database. No local database/server is started for this increment.

The integration test requires its own `PLATFORM_TEST_POSTGRES_ROLLBACK_DSN` and `GPUOPS_DISPOSABLE_POSTGRES_ROLLBACK_FIXTURE=1`. It does not use `PLATFORM_TEST_POSTGRES_DSN`, shared-state credentials or existing application data. Its target guard requires the named database, `localhost:55432`, `sslmode=verify-full` and an explicit CA path, rejecting additional connection options such as service/hostaddr overrides. Before schema writes it verifies that the effective schema is `public` and has no relations or functions; an existing `release_state` is also refused. The workflow uses only its existing synthetic fixture credentials and temporary CA.

The test observes server version and negotiated TLS. It then uses the real `PostgresReleaseStore` and operations schema to:

1. Approve/promote synthetic `candidate` from `stable`; approve `next` and start its five-percent canary at generation 4, with no qualifying traffic samples.
2. Refuse rollback to `next` and verify unchanged state/history.
3. Install an owned function/trigger rejecting only rollback event inserts. Require the real adapter's `SharedStateUnavailable`, caused by PostgreSQL `RaiseException` / SQLSTATE `P0001`.
4. Reopen the store with new connections and verify exact active/previous revisions, generation, approval, canary and event history equal the pre-fault snapshot.
5. Remove the fixture trigger/function, retry the intended rollback, and reopen again: generation 5, active `stable`, previous/approval/canary cleared, exactly one rollback event from `candidate`.
6. Refuse a stale generation-4 retry and verify unchanged final state/history.

The fixture registers idempotent fault cleanup even if an assertion fails. Its CI database remains disposable. It never drops application state, restores shared data, kills a database or changes credentials.

## Commands and evidence

Without the dedicated environment, this command runs the pure target guard and explicitly **skips** the database integration:

```powershell
python -m unittest discover -s tests -p test_postgres_rollback_atomicity.py -v
```

The local result was one passing guard test with 12 rejection subcases and one skipped integration test. Project lint also passed. No local PostgreSQL result is claimed. The dedicated workflow step sets the two fixture variables only for its separate command, runs both tests, and uploads `postgres-rollback-audit-fixture-evidence` with seven-day retention.

The test emits one allowlisted JSON aggregate on stdout, including completed checks, server version, observed error class/SQLSTATE and final synthetic release state. It prints no DSN, connection settings, token or database payload. Exceptions leave `passed: false` and identify only their class in the aggregate; partial checks cannot establish a completed pass. CI job success additionally requires all test and cleanup assertions to succeed. Exact code, logs and the artifact are linked in the PR; downloaded evidence is retained locally.

Full-suite jobs intentionally skip this dedicated-database integration. The separate PostgreSQL step must run it without that skip; a green generic unit job alone cannot establish PostgreSQL audit-fault coverage.

## Limits and release decision

This is a real PostgreSQL **synthetic database transaction** check. It is distinct from CPU-only target controls, SQLite evidence and real-model GPU inference. It does not exercise gateway authorization/readiness during rollback, database connection loss, process/power failure, WAL/storage loss, replica failover, off-host/PITR restoration or end-to-end service recovery. No recovery latency, production RTO or cost comparison is measured.

Passing this fixture cannot approve labels, promote a real model or close production acceptance. Independent held-out label review/final inference remain pending at the owner's request. GPU startup/host budget/supervision, the retained intermittent Kubernetes connection failure, private staging and enterprise acceptance remain unresolved. [Acceptance dependencies](ACCEPTANCE-HANDOFF.md).
