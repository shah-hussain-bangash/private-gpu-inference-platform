# Cancellation during owned cgroup cleanup

At parent source `0417bc8c279419dca692a592b231c85a389ad1c4`, `OwnedCgroupWorkload.abort()` caught ordinary child errors but allowed `KeyboardInterrupt` or `SystemExit` during direct-child termination/wait to skip the subsequent owned-scope kill. The claim remained, but descendant cleanup was not attempted. Two simulated pre-fix checks reproduced this omission: **2 tests / 0.009 s / two failures / no skips**.

Handled cancellation in direct-child cleanup is now retained while the existing owned-scope kill/empty observation is attempted. Cancellation in scope cleanup is likewise retained. Failed child/scope receipts remain failed; where writable, the journal records `cleanup-unconfirmed` with exception classes only. The lifecycle lock is released, then the original cancellation is re-raised. A later journal cancellation cannot replace the first one. No cancelled cleanup is converted to confirmed cleanup or permission to resume.

Only the new attempt's retained handle and exclusively owned scope are eligible. No PID/scope adoption, new signal target, controller/parent change, automatic workload retry or deployment setting is introduced. The helper source-bundle digest changes with the primitive; historical native preflight results retain their original identity and do not validate this source.

## Observed verification

Native Windows Python 3.14.8, 21 December 2026:

| Selection | Result |
| --- | --- |
| Original two tests before the fix | 2 / 0.009 s / two failures / no skips |
| Final cancellation, containment, bridge, watchdog and host-monitor selection | 101 / 0.964 s / zero failures/errors / 30 Linux-only skips |

All four new tests run cross-platform using simulated owned process handles and ordinary temporary files standing in for cgroup interfaces. They cover child wait/termination interruption, preservation of the first cancellation despite a later journal interrupt, and interrupted scope kill with no false empty-scope receipt. Tests verify the claim and group ownership remain, the lock is released and workload release is refused. These checks do not send a real signal or write a real cgroup. Twenty original Linux containment/bootstrap checks and ten Linux private-pipe checks skip on Windows; Linux CI exercises supported native CPU scenarios separately.

An intermediate post-fix run of the original two tests passed in 0.046 s before the final two cases were added. Neither test duration nor simulated scope state is a model/worker recovery measurement.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_cgroup_abort_cancellation test_cgroup_workload test_bridge_scope_drain test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

[Provenance and preserved inputs](../evidence/cgroup-abort-cancellation-provenance-2026-12-21.json), [parent CI](../evidence/bridge-scope-drain-ci-50739858362.json), [current revision/merge and CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Operational boundary

This is best-effort cleanup around handled Python cancellation, not an uninterruptible critical section, proof of kernel containment, hard real-time abort or protection against abrupt helper/VM/host loss. Repeated external interruption between guarded operations and native/filesystem stalls remain possible. Missing/failing evidence preserves uncertainty; a failed journal write provides no durable cancellation receipt. Retained claims and handles require reconciliation, not automatic clearing/adoption.

Actual delegated Phase A containment/abort, real-model supervision/startup, independent bilingual review and explicitly resumed final inference remain pending. Network-timeout cause, persistent approval restart/distributed behavior and application/private-staging acceptance remain open. No model/GPU/WSL startup, frozen input/threshold change, existing service/configuration/credential/shared-state change, provisioning, deployment or merge. Overall release stays blocked. See [containment architecture](WORKLOAD-CONTAINMENT.md), [external watchdog](EXTERNAL-WATCHDOG-BRIDGE.md) and [bounded experiment prerequisites](BOUNDED-STARTUP-EXPERIMENT.md).
