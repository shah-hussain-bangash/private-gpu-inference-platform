# Retain claims after uncertain cgroup creation

At parent source `4c9ea72faff7552fc2e88beb29717323918a4e0a`, a directory creation could take effect before ownership was recorded. If that boundary raised, abort treated the missing in-memory ownership flag as no scope, reported confirmed cleanup and removed the attempt claim while the directory remained. Two ordinary-filesystem fault checks reproduced this: **2 tests / 0.035 s / two failures / no skips**.

The checks inject an exception/cancellation immediately after creating an ordinary temporary directory. They are **not observed kernel-cgroup or native OS interruption trials**, and create no child process.

The primitive now marks creation uncertain before the exclusive mkdir and clears that marker only after ownership is recorded, or after an explicit FileExistsError refusal. Uncertain creation makes cleanup unconfirmed and records scope_creation: UnconfirmedCreation; an unowned uncertain scope is not described as empty. The claim remains, release remains refused and no uncertain directory is adopted, signalled or removed.

## Ownership outcomes

| Creation outcome | Result |
| --- | --- |
| Creation takes effect, then injected interruption/error before ownership record | Claim retained; unconfirmed cleanup; unknown scope untouched |
| Other mkdir error with no directory visible | Claim still retained conservatively; absence is not used to clear uncertainty |
| Exclusive creation refused because directory already exists | No adoption or kill/removal of that directory; this attempt's no-created-scope cleanup can complete |
| Creation confirmed, later limit write fails | Ownership is known; existing wait/kill/empty/removal/journal checks can clean the owned scope |
| Normal confirmed creation | Existing owned-scope cleanup and claim removal remain available |

Confirmed cleanup after an exclusive refusal describes the new attempt's resources; it does not assert that a pre-existing directory is empty, healthy or ours. Generic failures may retain a claim even if no directory was created. This is an intentional availability tradeoff requiring reconciliation, not automatic retry or directory adoption.

## Observed verification

Native Windows, 21 December 2026: **137 tests / 0.971 s / zero failures/errors / 32 platform skips**. Six new cross-platform cases use ordinary temporary files in place of cgroup interfaces. They cover the two interrupted-creation cases, a generic no-directory failure, existing-directory preservation, normal owned cleanup and cleanup after a limit-write failure. Child creation is mocked and never invoked by these new cases. The earlier original two-case post-fix check passed in 0.032 s before expansion.

Existing platform skips are twenty Linux containment/bootstrap, ten original private-pipe and two newer Linux helper-process cases. Source-bound Linux CI/results and tested merge are recorded in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Passing these injected filesystem cases does not demonstrate an actual delegated cgroup or model cleanup.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_cgroup_creation_uncertainty test_helper_finalization test_helper_cleanup_lifecycle test_observer_stop_failures test_bridge_cleanup_cancellation test_cgroup_abort_cancellation test_cgroup_workload test_bridge_scope_drain test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

[Before/after provenance and preservation](../evidence/cgroup-creation-provenance-2026-12-21.json), [parent CI](../evidence/helper-finalization-ci-50749385820.json), [containment operations](WORKLOAD-CONTAINMENT.md), [watchdog architecture](EXTERNAL-WATCHDOG-BRIDGE.md).

## Remaining boundaries

The marker is in-memory state under a trusted coordinator/filesystem contract, not atomic syscall/memory updates, crash/power-loss durability, a hostile-filesystem boundary or cross-host ownership. The existing fixed claim remains the block on overlap. Missing/failing journal persistence remains uncertainty; no reset/reconcile command is introduced. Do not remove claims to retry. Model/host budgets and explicit operator-provided delegated scope remain prerequisites.

Independent bilingual review is still 0/30 and final inference paused. Actual kernel containment/abort, GPU/model startup/quality/capacity/release/recovery, network cause, persistent approval restart/distributed behavior and private-staging acceptance remain open. No new GPU/model, serving or recovery measurement, local WSL startup, existing service/configuration/credential/shared-state change, provisioning, deployment or merge. Earlier failures and frozen quality inputs remain preserved; release stays blocked.
