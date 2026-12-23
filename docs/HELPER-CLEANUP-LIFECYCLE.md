# Cleanup is terminal for CPU helper workload creation and release

At parent source `5401132c973c999761fed1c4b5d232257ff93adf`, an abort before preparation cached a confirmed no-workload receipt but still allowed preparation in that session. Later cleanup could reuse the empty receipt despite a newly created owner. An unconfirmed abort of a paused owner also left release enabled. Two mocked-owner checks reproduced both accepted operations: **2 tests / 0.003 s / two failures / no skips**. They did not create a real workload.

The helper now marks cleanup started before consulting its cache or calling the owner. This monotonic session flag refuses all later prepare/release operations, including after unconfirmed, failed or interrupted cleanup. It is server-owned and cannot be supplied/reset in request fields. Abort/exit remain available to resolve cleanup and retrieve the existing receipt. No response schema, task/resource limit, claim path or model permission changes.

| Operation sequence | Required behavior |
| --- | --- |
| Abort with no owner, then prepare | Prepare refused before owner construction; cached empty receipt remains applicable |
| Paused owner, unconfirmed abort, then release | Release refused without calling owner release; cleanup remains unconfirmed |
| Direct cleanup raises or is cancelled, then release | Release refused; original cleanup exception/cancellation still propagates |
| Unconfirmed abort, later explicit abort succeeds, then exit | Owner cleanup retried; confirmed receipt reused only in the same terminal session |
| Fresh prepare, release, abort, exit | Existing valid flow preserved |

This makes cleanup terminal for **workload permission**, not for receipt retrieval or explicit cleanup retry. It does not turn an unconfirmed receipt into a pass. The private RPC's ok flag still means the request was handled; the cleanup.status field must independently confirm cleanup. The helper source-bundle digest changes with this code; historical helper observations retain their old source identity.

## Observed local verification

Native Windows, 21 December 2026: **124 tests / 0.845 s / zero failures/errors / 31 platform skips**. Five new mocked-owner cases cover forbidden transitions, direct cleanup failure/cancellation, explicit cleanup retry and the valid flow. One additional new Linux-only pipe test skips on Windows, alongside twenty original containment/bootstrap and ten private-pipe cases.

The Linux-only test starts the fixed CPU helper over real private pipes, sends abort before prepare, and requires refusal before owner/filesystem lookup. It never prepares a cgroup or workload. The Windows run does not exercise that case; source-bound Linux results and tested source/merge are recorded in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). It is not a local WSL execution or kernel-containment proof. An intermediate original two-case post-fix run passed in 0.002 s before expansion.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_helper_cleanup_lifecycle test_observer_stop_failures test_bridge_cleanup_cancellation test_cgroup_abort_cancellation test_cgroup_workload test_bridge_scope_drain test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

[Before/after source and preservation ledger](../evidence/helper-cleanup-lifecycle-provenance-2026-12-21.json), [parent CI](../evidence/observer-stop-ci-50745150326.json), [bridge architecture/operations](EXTERNAL-WATCHDOG-BRIDGE.md).

## Remaining acceptance

This is a trusted private-pipe CPU session invariant, not authentication, a hostile-code sandbox, durable cross-process coordination, actual kernel cleanup or real-model supervision. A new helper/session does not authorize reuse of an uncertain fixed claim. Existing ownership, source binding, host observation and claim reconciliation requirements remain.

Independent bilingual review remains 0/30 and final inference paused. Actual delegated containment/abort, supervised GPU startup, real-model quality/capacity/release/recovery, unresolved network cause and persistent approval restart/distributed behavior remain open. No new GPU or real-model measurements were collected; prior native observer results are retained history. Original services/settings/credentials/shared state, frozen thresholds/prompts/data and earlier failures are unchanged. No WSL startup, provisioning, deployment or merge. Overall release remains blocked.
