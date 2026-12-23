# Backup publication portability and capability receipts

At parent `551c77ca5af2a069fdb2ed308f33d8e2eacfb5a7`, the Windows backup control failed while syncing a read-only file descriptor, and the combined model-manifest control failed when it attempted privileged symlink creation. These were separate from the passing Linux controls.

## Observed native Windows behavior

Unchanged parent: **2 tests / 0.225 s / 2 errors**. A separate owned temporary-file probe recorded read-only `rb` fsync failing with OSError/errno 9, read/write `r+b` fsync completing, and the POSIX-style directory open failing with PermissionError/errno 13. No live database, ACL, privilege, driver or workstation setting changed. [Sanitized native probe](../evidence/backup-fsync-native-2026-12-21.json).

Python documents that [os.fsync uses the Windows CRT flush operation](https://docs.python.org/3.14/library/os.html#os.fsync), and [Windows chmod does not enforce POSIX permission bits](https://docs.python.org/3.14/library/os.html#os.chmod). The probe records this workstation's actual behavior; it does not establish identical behavior for every filesystem/runtime.

The candidate opens its new owned snapshot with `r+b`, hashes it, flushes the Python buffer and fsyncs the writable descriptor before publication. This does not truncate or change snapshot contents. POSIX parent-directory fsync remains required and its failure is not ignored. This implementation does not implement Windows directory flushing.

## Receipt contract

A successful return means the SQLite snapshot passed the existing isolated structural restore checks, its file flush completed, and exclusive hard-link publication returned successfully. It is not a power-loss, full-service recovery or production-backup acceptance decision.

| Receipt | POSIX path | Native Windows path |
| --- | --- | --- |
| `publication.file_sync` | completed | completed |
| `publication.directory_sync` | completed required; failure raises | not-supported-by-this-implementation |
| `permissions.posix_mode` | observed mode; 0600 asserted in Linux controls | null |
| `permissions.windows_acl_verified` | false; no Windows ACL claim | false; inherited ACL not reviewed |
| `publication.power_loss_tested` | false | false |

Use a trusted private parent directory. Windows ACL privacy and directory-entry durability remain explicit acceptance prerequisites. Where the required policy needs confirmed directory sync, the Windows receipt does **not** satisfy it. No live private database was backed up for these tests.

Publication keeps the existing no-overwrite hard-link operation. It never falls back to a replacing rename or truncates an existing destination. If another file appears after the initial check, publication fails and preserves that file.

A parent-directory sync failure after publication raises `BackupPublicationUnconfirmed` and keeps the valid snapshot for reconciliation. CLI exit **3** identifies this known published/unconfirmed state without printing paths or raw exception text. Other failures exit **1**, with wording that instructs inspection instead of assuming no destination exists. Argument parsing retains its normal exit **2**. Do not overwrite or delete a retained snapshot merely to make a retry pass.

## Verification and manifest capability handling

Final native Windows Python 3.14.8 selection: **58 tests / 27.737 s / no failures or errors / 2 capability skips**. Eight new backup controls verify actual snapshot state/hash, pending approval/canary/audit preservation, writable flush handles, validation/flush failures before publication, existing/racing destinations, retained post-publication failure and sanitized CLI exit 3.

The model-manifest hashing assertion is now its own test. Actual symlink rejection is a separate integration case, skipped only for the observed Windows privilege error 1314. Hashing runs regardless of that privilege. The production model-manifest implementation is unchanged; actual symlink refusal must execute in Linux CI and is not claimed as locally verified on Windows. The second native skip is the pre-existing POSIX-only archive-durability case. No machine privileges were changed.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_backup_publication test_enterprise_operations test_operations_platform test_shared_recovery test_durable_evidence_check -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Audit exit 1 remains expected: retained consistency verified; model release blocked.
```

[Source/preservation ledger](../evidence/backup-portability-provenance-2026-12-21.json) retains the parent failures and all 242 earlier artifacts plus protected inputs. [Parent durable-intent CI](../evidence/durable-replay-intent-ci-50785377635.json) retains its original source/merge. Current publication source/merge and full CI results belong to [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Native measurements preceded publication; exact source hashes identify the tested edits.

This closes the reproduced Windows file-flush error and separates the unavailable symlink capability from ordinary hashing verification. It does not certify Windows ACLs, directory persistence, malicious-filesystem races, power loss, off-host restore, RPO/RTO or private-staging acceptance. Existing staged models, services, credentials, shared databases and unrelated projects are unchanged. Independent review remains 0/30, final held-out inference stays paused, and no new model/GPU/quality/load/recovery/cost measurement was obtained.

Later [cooperative copy-budget controls](BACKUP-COPY-BUDGET.md) address SQLite lock-retry waits before publication. The 58-test results above remain this portability milestone's historical measurements; current copy-budget/native/CI results are separately source-bound.
