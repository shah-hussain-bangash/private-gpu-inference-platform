# Windows fault-fixture connection cleanup

The expanded native Windows run recorded at source 8e3804e ran 38 tests with three temporary-SQLite cleanup errors and one POSIX-fork skip. Fault fixtures used sqlite3 connection context managers, which control transaction commit/rollback but do not close the connection. Handles could remain open until garbage collection and prevent temporary-directory cleanup on Windows.

Six existing test connections now use explicit closing around the existing transaction context. Transaction exit still commits or rolls back before connection closure. This covers fence event reads/fault setup, the shared journal-fault helper and trigger repair. Application code, fault assertions, retry behavior, approval scopes, thresholds, datasets and credentials are unchanged. No test is skipped or weakened to obtain this result.

## Observed verification

Native Windows Python 3.14.8, 21 December 2026:

| Selection | Result |
| --- | --- |
| Approval visibility + operations + process approval | 38 tests / 10.913 s / one POSIX fork skip / zero errors |
| Evidence fence | 14 tests / 12.137 s / one optional POSIX skip / zero errors |

The first is the same module selection that previously produced the three errors. These are separate runs of synthetic inference/owned SQLite fault tests, not GPU quality, worker recovery or private-staging measurements. The old failure remains recorded in [approval visibility](APPROVAL-POLICY-VISIBILITY.md).

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_approval_policy_visibility test_operations_platform test_process_approval
python -m unittest test_evidence_fence
python -m rehearsal.documentation_links
```

No new unit test mirrors this resource-lifetime edit: the existing native temporary-directory cleanup and fault/rollback assertions exercise it directly. Full current-source CI and tested merge are recorded in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). [Provenance](../evidence/windows-fault-cleanup-provenance-2026-12-21.json) preserves prior artifacts and protected inputs; [parent CI](../evidence/approval-policy-visibility-ci-50056179908.json) remains bound to 8e3804e.

## Remaining acceptance

This closes the identified native test-fixture cleanup issue only. Default persistent approval behavior across simultaneous failed revocation writes/restarts/replicas, unresolved switchback TCP failures, actual supervised model startup, representative application acceptance and intended-environment recovery remain open. Independent bilingual review remains pending 0/30 and final held-out inference paused. No approved private staging is available; no cost advantage is demonstrated. See [acceptance dependencies](ACCEPTANCE-HANDOFF.md).

No model/WSL startup, original service/settings/credential/database/shared-state change, provisioning, external deployment or merge.
