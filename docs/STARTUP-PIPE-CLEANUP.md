# Startup pipe descriptor cleanup

At parent source `5324de984674bb65b90504a65eb21a1b312248e0`, a read-descriptor close error in startup finalization could replace the original process-factory error and skip write-descriptor cleanup. A failed initial parent write close could also be retried by descriptor number in finally. Two simulated checks reproduced both: **2 tests / 0.007 s / two failures / no skips**.

Startup now attempts each still-owned descriptor independently. The initial write descriptor is removed from automatic cleanup before its close attempt, with uncertainty recorded first; a failed/uncertain close is not retried by number. Close failures record only fixed read/write roles and exception classes. Unknown descriptor closure prevents confirmed abort and retains the fixed claim, even when child wait and scope-empty receipts are otherwise satisfied.

Exception ordering is explicit: the first handled cancellation (KeyboardInterrupt/SystemExit) wins; otherwise the original startup/receipt exception is preserved. If startup itself succeeded, a close error is raised. The primary exception is captured within this startup attempt, so an unrelated exception being handled by the caller cannot hide a close failure.

This does not assert that an attempted close succeeded. Uncertain closure has no automatic retry/reset/adoption path; descriptor numbers are not exported as diagnostics or retained for later signalling/closing. Parent resource uncertainty remains separate from successful child/scope cleanup.

## Observed verification

Native Windows, 21 December 2026: **144 tests / 0.844 s / zero failures/errors / 32 platform skips**. Seven new cross-platform cases use simulated pipe descriptors and process factories, with ordinary temporary files. They cover primary-error preservation and both closes, no duplicate uncertain write close, cancellation ordering, unrelated caller exception context, normal handshake, early receipt EOF and claim retention after other cleanup.

No real pipe, child, signal or kernel scope is created by these new cases. Linux CI also runs the existing native CPU bootstrap/private-pipe scenarios; their scope remains distinct from actual delegated containment/model acceptance. Source-bound results and tested merge are recorded in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

Intermediate checks passed the original two cases in 0.009 s, then 143 related tests / 1.758 s with 32 skips. Review added the caller-exception negative control and explicit local exception capture before the final 144-case selection. These are development runs, not independent quality or latency samples. The 32 Windows skips are twenty Linux containment/bootstrap, ten original private-pipe and two newer helper-process cases.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_startup_pipe_cleanup test_cgroup_creation_uncertainty test_helper_finalization test_helper_cleanup_lifecycle test_observer_stop_failures test_bridge_cleanup_cancellation test_cgroup_abort_cancellation test_cgroup_workload test_bridge_scope_drain test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

[Source/before-after/preservation ledger](../evidence/startup-pipe-provenance-2026-12-21.json), [parent CI](../evidence/cgroup-creation-ci-50752426876.json), [containment operations](WORKLOAD-CONTAINMENT.md), [external watchdog](EXTERNAL-WATCHDOG-BRIDGE.md).

## Operational boundary

The guard covers descriptors returned to this startup attempt and handled Python failure/cancellation. It is not atomic pipe/process creation, an uninterruptible critical section, crash durability, exhaustive FD discovery or protection against abrupt host loss/native stalls. It neither adopts resources nor resets a retained claim. Unknown closure requires reconciliation; existing parent-process exit does not by itself establish remote workload cleanup. CPU helper source-bundle identity changes with this primitive; frozen model/prompt/data/thresholds do not.

Independent bilingual review remains 0/30, final inference paused. Actual delegated kernel containment/abort, real-model GPU startup/quality/capacity/release/recovery, network cause, persistent approval restart/distributed behavior and private staging acceptance remain open. No new GPU/model, serving, recovery or cost measurements, local WSL startup, original service/settings/credential/shared-state change, provisioning, deployment or merge. Release stays blocked and historical failures remain preserved.
