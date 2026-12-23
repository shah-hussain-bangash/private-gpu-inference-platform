# Guarded final cleanup and failure reporting in the CPU helper

At parent source `a948ebcdf8793247d85e6f80b60c42b36fda5904`, the helper's final clean call was outside its error handler. A cleanup exception could replace the recorded primary error with an uncaught traceback. Its returned cleanup result was ignored. Two injected boundary checks failed before the change: **2 tests / 0.006 s / two failures / no skips**.

The second check supplies a contradictory mocked confirmed exit receipt followed by unconfirmed final cleanup. It is a defensive wrapper fault test, **not an observed false success from the ordinary CpuSession cache**, which normally reuses the same confirmed receipt. No model or real workload ran in either pre-fix check.

The existing pipe loop is extracted unchanged into a private function. The CLI keeps an exit code until final cleanup is assessed. A cleanup exception, handled cancellation or non-confirmed result now forces exit 2 and attempts a fixed failed frame with phase cleanup and cleanup.status unconfirmed. If an earlier error occurred, its sanitized category remains in primary_error_type alongside the final cleanup category. An interrupted/broken error-report write cannot prevent the final cleanup attempt.

Healthy explicit exit with confirmed final cleanup still returns 0 and sends no extra failure frame. EOF/lease expiry remains nonzero even when cleanup is confirmed. The existing final cleanup call/retry remains; no new workload, startup retry or lease/frame/time budget is introduced. The helper source-bundle digest changes with source.

## Observed local checks

Native Windows, 21 December 2026: **131 tests / 0.792 s / zero failures/errors / 32 platform skips**. Six new simulated CLI cases cover primary/cleanup errors, contradictory final status, cancellation, report-write interruption, healthy exit and EOF. An additional Linux-only child-process fault check skips locally, along with 31 existing platform cases. The earlier original two-case post-fix check passed in 0.002 s before expansion.

The Linux check starts a new CPU-only Python helper with a test-only cleanup method that raises OSError. It requires actual process exit 2, empty stderr, a phase-cleanup failure frame and no injected private marker in stdout. It creates no owner, workload or cgroup. Source-bound Linux results and tested merge are recorded in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19); this is not local WSL, kernel-failure or model evidence.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_helper_finalization test_helper_cleanup_lifecycle test_observer_stop_failures test_bridge_cleanup_cancellation test_cgroup_abort_cancellation test_cgroup_workload test_bridge_scope_drain test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

[Before/after source and preservation ledger](../evidence/helper-finalization-provenance-2026-12-21.json), [parent CI](../evidence/helper-cleanup-lifecycle-ci-50746973501.json), [helper lifecycle](HELPER-CLEANUP-LIFECYCLE.md), [bridge architecture/operations](EXTERNAL-WATCHDOG-BRIDGE.md).

## Boundaries

Failure reporting is best effort: broken pipes, native stalls or abrupt host/helper loss may prevent a terminal frame. Frames export fixed phases/status and existing error categories, not raw exception text or returned cleanup objects. Unknown exceptions/cancellation retain the existing UnexpectedError category. This CLI represents handled cancellation with nonzero exit; coordinator/ownership APIs retain their separate cancellation-propagation contracts. Argument-parser behavior is unchanged and is not a general secret-anonymization boundary.

A previously emitted response cannot be retracted. The bridge still requires successful helper exit and scope-bound cleanup/exit receipts; a nonzero final process exit cannot confirm cleanup. No durable final frame, remote cleanup, kernel containment, real-model supervision or service RTO is established by these tests.

Independent bilingual review remains 0/30 and final inference paused. GPU/model startup/quality/capacity/release/recovery, actual delegated containment, unresolved network cause, persistent approval restart/distributed behavior and private-staging acceptance remain open. No new real-model or GPU measurements, local WSL startup, original service/settings/credential/shared-state change, provisioning, deployment or merge. Frozen quality inputs and earlier failures are preserved; release stays blocked.
