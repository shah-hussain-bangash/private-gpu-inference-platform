# One cooperative budget for isolated SQLite restore copies

## Reproduced gap

Parent `8233c13cdec511f3321f9f3bb6ce5b47ee872f0f` bounded the backup publisher's first copy, but the separate `snapshot_restore` utility still used unbounded SQLite backup retries. In an owned temporary rollback-journal database under `BEGIN EXCLUSIVE`, it was still waiting at the external five-second watchdog. The owned child was reaped after **5.022942 s**, including startup/cleanup; source bytes were unchanged. Forced termination left one temporary restore directory until the enclosing test directory removed it. This records the observed wait, not an experimentally measured infinite duration.

## Resulting behavior

`snapshot_restore(source, copy_timeout=30.0)` now validates a finite budget in `(0, 300]` before any source or temporary-directory access. One monotonic deadline covers **both** source-to-snapshot and snapshot-to-restored copy stages. Each copy uses 256-page steps, zero SQLite busy timeout, retry sleep up to 0.05 seconds and progress checks including BUSY/LOCKED/DONE, with checks before/after the call. The second stage cannot reset the allowance.

The backup and restore entry points share the unchanged budget validator in `rehearsal.sqlite_copy_budget`; existing backup imports and behavior remain available. The backup publisher still has its own initial-copy budget; restore validation has this separate default budget. They are not one whole-command deadline.

The staging collector accepts `--restore-copy-timeout-seconds`, default 30. Programmatic settings are validated before identity/client work. Existing Python collector argument objects without the new attribute retain the default. The budget is passed to the restore thread; a timeout propagates instead of returning successful staging evidence. CLI failure exits 2, reports a sanitized error type and prints no successful JSON.

Successful restore receipts add `restore_copy` containing the configured timeout, observed copy elapsed time, `scope: sqlite-backup-progress-two-copies`, `copy_stages: 2` and `hard_wall_clock_bound: false`. Existing integrity, foreign-key, generation, counts and release-state checks retain their meanings.

**This is cooperative copy control, not a hard I/O, integrity-query or whole-command deadline.** Source/path access, temporary file creation, OS stalls, SQL validation, identity calls and cleanup have separate timing. Progress callbacks cannot interrupt a blocked system call. Cancelling an asynchronous caller does not establish that a thread has stopped. External supervision and reconciliation after uncertainty remain intended-environment acceptance work. The [Python backup API](https://docs.python.org/3.14/library/sqlite3.html#sqlite3.Connection.backup) documents its page/progress/sleep interface.

The source stays read-only and both output copies live in a new disposable directory. Expiry closes owned connections and removes that directory through normal exception cleanup. No existing database is restored over, no operation retries automatically and no release approval is created or cleared.

## Native observations and tests

Windows Python 3.14.8; owned temporary databases and deterministic clocks:

| Check | Observed result |
| --- | --- |
| Parent locked-source probe | Waiting at external 5-second watchdog; owned child reaped, source unchanged |
| Candidate direct call, 0.15 s budget | Timeout at **0.217373 s**, zero remaining restore directories, source release-state/audit unchanged |
| Explicit retry after unlock, 2 s budget | Integrity/foreign-key/release-state checks passed; both copies took **0.0236569 s**; cleanup confirmed |
| Related local selection | **78 tests / 20.566 s / zero failures or errors / two capability skips** |

Parent timing includes child startup/cleanup; candidate timing surrounds a direct call. This is not a matched speed comparison or service recovery RTO. Capability skips remain actual Windows symlink privilege and pre-existing POSIX-only archive directory durability.

Eight new methods cover actual contention/cleanup/retry, one shared deadline and late DONE, active multi-page expiry, invalid API/CLI values before I/O, sanitized timeout failure, programmatic validation before network access and collector propagation. Copy-boundary tests use real SQLite with controlled clocks; the lock regression has a five-second owned-child watchdog. Existing backup, release-state, gateway and evidence compiler tests also ran.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_restore_copy_budget test_production_readiness test_backup_publication test_enterprise_operations test_operations_platform test_shared_recovery test_durable_evidence_check -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Expected audit exit 1: verified retained consistency, release block.
# Future collector usage against an approved environment; not executed here:
python -m rehearsal.staging_checks --origin https://APPROVED --deployment APPROVED --revision FULL_GIT_SHA --state-db APPROVED.sqlite --restore-copy-timeout-seconds 30
```

[Native lock/retry evidence](../evidence/restore-copy-budget-probe-2026-12-21.json), [source/preservation ledger](../evidence/restore-copy-budget-provenance-2026-12-21.json), [parent backup-budget CI](../evidence/backup-copy-budget-ci-50792250703.json), [current PR source/merge/CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Native measurements precede publication and use exact LF source hashes; measured Git revision remains null.

This extends the [backup copy budget](BACKUP-COPY-BUDGET.md); [Windows publication capability limits](BACKUP-PUBLICATION-PORTABILITY.md) remain. It does not establish private ACL/directory durability, power-loss/off-host restore, RPO/RTO, full service recovery, independent model quality or private-staging acceptance. Review remains 0/30, final inference paused and overall release blocked. No model/GPU/WSL startup, live database, existing service/settings/credentials, shared state, paid provisioning, external deployment or merge changed.

Later [SQLite logical fidelity checks](SQLITE-RESTORE-INTEGRITY.md) strengthen the previously three-column structural restore gate. Approval/canary/audit/fingerprint mutations now block acceptance and publisher output. The copy-budget measurements above remain historical; declared logical comparison has its own scope and does not extend the cooperative deadline to SQL validation.

The collector's later [identity-response checks](STAGING-RESPONSE-CONTRACT.md) strengthen its protocol observations without changing these copy budgets. A valid isolated restore cannot make an invalid application/identity response pass; semantic quality and intended-environment acceptance remain separate.
