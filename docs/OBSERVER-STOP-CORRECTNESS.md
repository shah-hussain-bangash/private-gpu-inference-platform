# Native observer stop: independent signal, wait and log cleanup

At parent source `99976164474860faf828b18bc8546f9645a492f8`, an exception or cancellation during observer termination skipped its wait, and a failed wait or uncertain creation left the parent's log handle open. Three simulated checks reproduced the omissions: **3 tests / 0.005 s / three failures / no skips**.

Signal, wait/escalation and parent-log closure now have independent failure handling. Wait is attempted even after a signal error; the parent log gets a close attempt even without a child wait receipt or confirmed creation. This closes only the parent's copy, not a possibly running child's inherited handle. Confirmed cleanup requires the existing wait/no-child condition and no recorded failures. Uncertain creation remains explicit. A disappearing child during escalation still requires a successful subsequent wait. Original KeyboardInterrupt/SystemExit is re-raised after cleanup attempts and cannot be replaced by a later log-close interrupt. Fixed-role exception classes preserve diagnostics without raw messages.

## Simulated verification

Native Windows, 21 December 2026: **118 tests / 0.790 s / zero failures/errors / 30 Linux-only skips**. Nine new cross-platform checks cover signal/wait/log failures and cancellation, uncertain creation, disappearance during escalation and the valid no-child case. Existing bridge, scope, watchdog and host-monitor checks remain. Twenty Linux containment/bootstrap and ten Linux private-pipe cases skip on Windows. An intermediate original three-case post-fix run passed in 0.004 s before expansion. These unit tests create no process.

## Actual read-only observer checks

Two newly created native Windows observer processes, 21 December 2026 at 06:40 UTC. Each had a fresh current guard observation before stop. Only their owned handles were targeted. No WSL, model, GPU query, cgroup, application service or existing observer was started/changed.

| Native case | Observed result |
| --- | --- |
| Normal stop | Confirmed wait; parent log closed; child exited; stop interval **0.002707 s** |
| Injected Python cancellation before initial termination | First wait timed out at the unchanged three-second bound; one real owned-handle kill, second wait successful; original interrupt re-raised; parent log closed; child exited; stop interval **3.012577 s** |

Both post-stop guards returned hold with observer-not-confirmed-running. No rescue cleanup was needed. Empty private stderr files were digest-bound. The harness line counts were separately checked against newline-terminated, parseable records: 2 and 13 respectively. Line counts alone are not completion evidence, and **no terminal completion is claimed**: they are terminated observer prefixes, not fully completed monitor runs. Stop intervals exclude process creation and first-observation time, are two individual trials and are not percentiles, inference-worker recovery or full-service RTO.

The cancellation trigger is a monkeypatched Python termination call; it is **not an actual OS Ctrl-C test**. The child, timeout, kill and successful waits are real. These scoped native checks do not establish model admission, GPU fit, delegated containment, remote cleanup or independent acceptance. One-MiB commit/physical floors are observation-only demonstration values, not accepted model budgets.

[Native aggregate](../evidence/observer-stop-native-2026-12-21.json) and [exact harness](../evidence/observer-stop-native-harness-2026-12-21.py) preserve these observations. Measurements used an uncommitted working tree, with no clean measured Git revision. Exact raw/LF source hashes and before/after identity are retained; the [provenance ledger](../evidence/observer-stop-provenance-2026-12-21.json) binds the tested source. Raw memory journals and workstation paths remain private. Current publication source/merge/CI lives in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19); [parent CI](../evidence/bridge-cleanup-cancellation-ci-50743118560.json) stays source-bound.

## Reproduce

Run unit checks without starting an observer:

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_observer_stop_failures test_bridge_cleanup_cancellation test_cgroup_abort_cancellation test_cgroup_workload test_bridge_scope_drain test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

The following separate Windows-only command creates two new read-only observers and exercises normal/injected stop, using a fresh unique directory under existing trusted private storage outside the checkout. It has no arbitrary-command/PID selector, model mode, WSL call or startup retry. Initial failure stops the trial sequence; any rescue cleanup is recorded and makes the trial fail rather than replacing its result.

```powershell
$env:PYTHONPATH=(Get-Location).Path
$env:OBSERVER_NATIVE_EVIDENCE_DIR='<existing private directory outside checkout>'
python evidence/observer-stop-native-harness-2026-12-21.py
```

Native/process/filesystem calls can stall; handled cancellation is not an uninterruptible critical section or protection against abrupt host loss. Parent-log closure is not proof of child exit, and a failed close remains unconfirmed. Existing coordinator handling keeps its blocking claim on cancellation or uncertain cleanup. Actual delegated containment/abort, real-model supervision/startup, independent bilingual review and authorized final inference remain pending. Historical network cause, persistent approval restart/distributed durability, application and staging acceptance stay open. Release remains blocked; no provisioning, deployment, credential/shared-state change or merge.
