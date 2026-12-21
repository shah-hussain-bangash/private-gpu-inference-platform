# SQLite logical restore integrity

## Reproduced false acceptance

At parent `4dcfbf648d5be4d908d1843e073c23f8a65eeaf1`, the SQLite restore check compared only `generation`, `active` and `previous`. Integrity, foreign-key and those three-column checks all passed after each independent mutation of an owned restored copy:

| Controlled mutation after the second copy | Parent legacy acceptance | Candidate legacy acceptance |
| --- | --- | --- |
| Approval cleared | Pass | Block |
| Canary removed | Pass | Block |
| Audit actor changed without changing row count | Pass | Block |
| Revision fingerprint changed without changing row count | Pass | Block |

These are deliberate temporary-database fault fixtures, not observed corruption of a live service. Source release-state and audit checks remained unchanged in each control. [Parent and candidate observations](../evidence/sqlite-restore-integrity-probe-2026-12-21.json).

## Resulting check

After both copy stages, the verifier compares the **first isolated consistent snapshot against its restored copy**, not against a later live-database read. Ordinary concurrent source changes therefore do not create comparison drift.

The comparison covers declared user schema (tables, indexes, triggers and views), all visible user-table columns and `sqlite_sequence` AUTOINCREMENT state. Rows are ordered by SQLite storage class and value with binary text collation, then compared in batches of 64. This preserves duplicate multiplicity and distinguishes INTEGER from REAL, text case under NOCASE columns, NULL and BLOB values. Identifiers are quoted; schema/row values and content digests are not exported.

New receipt fields are `schema_preserved`, `logical_content_preserved`, `sequences_preserved`, `tables_checked`, and explicit comparison scope/limits. The existing `release_state_preserved` flag now conservatively requires the three new comparisons as well as the prior revision/generation check. Existing backup-publisher and collector consumers therefore reject a mismatching restore without relying on their awareness of new fields. Backup publication fails before publishing a destination; collector CLI returns failure even when every identity flag passes.

The verifier refuses more than **128 user tables or 100,000 aggregate rows per copy**, including sequence rows, with a sanitized error rather than accepting a partial scan. These limits bound accepted logical input counts, **not** query wall-clock time, individual value size, sort memory or filesystem stalls. It reads trusted isolated SQLite copies; malicious-database sandboxing is not demonstrated.

The declared logical comparison excludes physical file layout, hidden/implicit rowids, SQLite optimizer statistics and byte-level equivalence. It trusts the first snapshot and the SQLite copy implementation; it does not independently authenticate the live source or prove that the source itself has the intended state. A schema mismatch conservatively leaves content/sequence flags false rather than claiming those checks completed. Existing copy budgets remain cooperative and exclude comparison/SQL validation. Windows directory/ACL, power-loss and intended recovery acceptance remain separate.

## Observed verification

Windows Python 3.14.8: **85 related tests / 22.410 s / zero failures or errors / two existing capability skips**. Seven new methods cover:

- All four parent false acceptances, with source-state/audit preservation.
- Healthy quoted identifiers, Arabic synthetic text, NULL/BLOB/duplicate values and sequence high-water state after deleting the largest row.
- Equal-count value/multiplicity, numeric storage-class, case, sequence and schema changes.
- A changed row beyond the first comparison batch.
- Row/table-limit refusal and no partial backup publication.
- Publisher refusal of every critical mutation.
- Collector failure despite passing synthetic identity flags.

These are software/SQLite fixtures, not independently reviewed language-quality samples. Native skips remain Windows real-symlink privilege and the pre-existing POSIX archive-durability case.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_sqlite_restore_integrity test_restore_copy_budget test_production_readiness test_backup_publication test_enterprise_operations test_operations_platform test_shared_recovery test_durable_evidence_check -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Expected audit exit 1: verified retained consistency, release block.
```

[Source/preservation ledger](../evidence/sqlite-restore-integrity-provenance-2026-12-21.json) binds the pre-publication native edits by LF hashes; measured Git revision remains null. [Parent restore-budget CI](../evidence/restore-copy-budget-ci-50796397201.json) retains its own source/merge and 1,143-test results. Current publication and CI are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). [Copy-budget scope](RESTORE-COPY-BUDGET.md) · [Publication capability limits](BACKUP-PUBLICATION-PORTABILITY.md).

Independent review stays 0/30, final held-out inference paused and overall release blocked. No live database/source data, existing service/settings/credentials, model/GPU/WSL or protected evaluation inputs changed. No new quality/serving/GPU-memory/recovery-RTO/cost measurement, paid resources, external deployment or merge. Representative/off-host restoration, intended state/authenticity, full-service recovery and private-staging acceptance remain pending.
