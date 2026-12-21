# Cooperative SQLite backup-copy budget

## Reproduced failure and change

At parent `8daf303f7801922f79a5759989efa6fef4d8e5a5`, `backup_state` set SQLite's connection timeout to three seconds but did not bound `Connection.backup` retries. An owned temporary rollback-journal database held under `BEGIN EXCLUSIVE` was still waiting after an external five-second watchdog. Only that owned child was terminated and reaped; no destination was published and the source stayed unchanged. Forced termination left one temporary candidate directory until the enclosing test directory was removed. This observation proves the five-second wait, not an experimentally observed infinite duration.

The candidate adds a **cooperative copy budget**, default 30 seconds, configurable through `backup_state(..., copy_timeout=...)` or `--copy-timeout-seconds`. Inputs must be finite, greater than zero and at most 300 seconds; booleans are rejected by the Python API. Validation occurs before database or temporary-directory access. These are backup-tool limits, not model quality thresholds or accepted service SLOs.

The source remains read-only. Its SQLite busy timeout is zero; the backup API retries with at most 0.05 seconds of sleep and checks a monotonic deadline before copying, at each 256-page progress callback (including BUSY/LOCKED/DONE) and after returning. Expired callbacks raise `TimeoutError` before restore validation or destination publication. Context managers close the owned connections and remove the candidate directory; an existing destination is still protected by exclusive hard-link publication.

Python documents [backup progress callbacks, page steps and retry sleep](https://docs.python.org/3.14/library/sqlite3.html#sqlite3.Connection.backup). A connection timeout alone is not the copy budget implemented here.

## Scope and receipt

Successful receipts add:

```json
"snapshot_copy": {
  "timeout_seconds": 30.0,
  "elapsed_seconds": 0.01,
  "scope": "sqlite-backup-progress",
  "hard_wall_clock_bound": false
}
```

The elapsed value above is an illustrative shape, not a measurement. Real native receipts are in the [probe evidence](../evidence/backup-copy-budget-probe-2026-12-21.json).

**This is not a hard wall-clock or whole-command deadline.** A blocked operating-system/SQLite call can delay progress callbacks. Path access, file creation, isolated restore validation, hashing, flushing, publication and cleanup are outside this copy budget. The separate `snapshot_restore` utility is unchanged. Intended operations requiring an overall deadline need an approved external supervisor and reconciliation after uncertain termination; this change does not supply that acceptance.

CLI copy timeout exits **1**, with sanitized error type and no successful JSON receipt. Invalid CLI budgets exit **2** before starting backup. Existing post-publication directory-sync uncertainty remains exit **3**. Inspect the destination after any failed or interrupted operation; never overwrite/delete an existing snapshot merely to retry. A deliberate retry after resolving contention is a new operator action, not automatic recovery.

## Observed local verification

Windows Python 3.14.8, owned temporary SQLite databases and controlled clocks only:

| Check | Observed result |
| --- | --- |
| Unchanged parent under exclusive lock | Still running at external 5-second watchdog; owned child reaped after 5.023069 s including cleanup |
| Candidate direct call, copy budget 0.15 s | `TimeoutError` observed after 0.205494 s; destination absent; zero candidate directories; source release state/audit unchanged |
| Explicit candidate retry after unlocking | Passed structural checks and exact release-state/audit comparison; copied in 0.0113315 s with a 2-second budget |
| Related selection | 64 tests / 24.125 s / zero failures or errors / two capability skips |

The parent watchdog includes child startup/cleanup; candidate timing surrounds a direct call. These are diagnostic observations with different timing boundaries, **not** a speed comparison, load benchmark or recovery RTO. Two skips remain actual Windows symlink privilege and the pre-existing POSIX-only archive directory-durability case.

Six new test methods cover real exclusive-lock timeout/cleanup/retry, late DONE, multiple successful page steps exceeding the budget, invalid Python values before I/O, invalid CLI values and sanitized timeout failure. Multi-page/DONE deadline checks use deterministic clocks with real SQLite copying. The locked-source regression runs an owned child with its own five-second watchdog so a broken retry loop cannot hang the test indefinitely.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_backup_publication test_enterprise_operations test_operations_platform test_shared_recovery test_durable_evidence_check -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Audit exit 1 is expected: retained consistency verified; release blocked.
# Future operator command, using approved source/private output directory:
python -m rehearsal.state_backup --source APPROVED.sqlite --destination NEW-SNAPSHOT.sqlite --copy-timeout-seconds 30
```

[Source/preservation ledger](../evidence/backup-copy-budget-provenance-2026-12-21.json) binds the locally tested edits by LF hashes; native measurements preceded publication, so measured Git revision remains null. [Parent portability CI](../evidence/backup-portability-ci-50788967506.json) preserves its own exact source/merge. Current source/merge and CI belong to [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

Windows directory persistence/private ACLs, power-loss/off-host restore, representative restore/RPO/RTO and private staging remain open. Independent labels remain pending 0/30 and final inference paused. No live database, existing service, GPU/model/WSL, credential, environment policy or protected evaluation input was changed. No new quality, serving, GPU-memory or service-recovery measurement, paid infrastructure, external deployment or merge.

Later [shared restore-copy controls](RESTORE-COPY-BUDGET.md) add a separate cooperative budget to the previously unchanged `snapshot_restore` utility. The initial backup-copy budget and historical measurements above remain distinct; neither budget is a whole-command deadline.
