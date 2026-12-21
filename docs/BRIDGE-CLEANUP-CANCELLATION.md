# Cancellation during CPU bridge cleanup

At parent source `14338f005e47d392202ab45fbf4299423a7ad9b9`, handled cancellation during helper cleanup bypassed launcher termination/wait; cancellation in the first final pipe close skipped the second pipe. The coordinator retained its claim, but those owned-resource cleanup steps were not attempted. Two simulated pre-fix checks reproduced both omissions: **2 tests / 0.003 s / two failures / no skips**.

The bridge now retains `KeyboardInterrupt`/`SystemExit` while attempting cleanup of its newly owned launcher. Signal and bounded wait have separate failure handling, so an interrupted signal does not skip the wait. The existing two-second timeout escalation remains limited to that retained handle. Once launcher wait is confirmed, both eligible pipes get independent close attempts; a cancelled close does not skip the other pipe. The original cancellation is re-raised after cleanup attempts and cannot be replaced by a later interrupt.

Every such failure leaves overall cleanup unconfirmed and uncached. Launcher exit does not establish remote scope cleanup; existing scope-bound abort/exit receipts, successful helper exit and reader/pipe closure remain necessary for success. A cancelled pending drain remains pending and sends no guessed abort RPC. If no launcher wait receipt exists, the bridge retains its handle and does not claim pipe cleanup. Existing coordinator handling retains the blocking fixed claim when bridge cleanup raises cancellation.

Failure fields contain exception classes and fixed roles only. `pipe_close_errors` distinguishes stdin/stdout without raw paths/messages; the existing `failures.pipe_close` summary remains. Actual exception class replaces the prior unconditional OSError label. The bridge does not adopt PIDs or introduce new signal targets, model support, automatic workload retries, longer waits or changed release criteria.

## Observed verification

Native Windows Python 3.14.8, 21 December 2026:

| Selection | Result |
| --- | --- |
| Original two checks before implementation | 2 / 0.003 s / two failures / no skips |
| Final bridge, containment, watchdog and host-monitor selection | 109 / 1.770 s / zero failures/errors / 30 Linux-only skips |

All eight new bridge tests run cross-platform with simulated RPC responses, handles, waits, reader state and pipes. They cover abort, handshake and pending-drain cancellation; a later signal/wait cancellation; timeout escalation; independent pipe closure/error redaction; and normal success caching. No subprocess, WSL instance, actual signal or kernel scope is created by the new tests. Twenty original Linux containment/bootstrap cases and ten Linux private-pipe cases skip on Windows; supported native CPU scenarios run separately in Linux CI. These checks are not real-model supervision or recovery measurements. An intermediate two-case post-fix check passed in 0.001 s before the expanded selection.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_bridge_cleanup_cancellation test_cgroup_abort_cancellation test_cgroup_workload test_bridge_scope_drain test_workload_watchdog test_host_monitor_guard test_windows_host_monitor
python -m rehearsal.documentation_links
```

[Before/after provenance and preservation](../evidence/bridge-cleanup-cancellation-provenance-2026-12-21.json), [parent CI](../evidence/cgroup-abort-cancellation-ci-50741419681.json), [current source/merge and CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Operational boundary

This is best-effort handling around guarded Python operations. OS/process/pipe calls can stall; abrupt host/VM/helper loss and interruption between guarded operations are not made safe or uninterruptible. A launcher wait does not prove remote workload/descendant cleanup. No durable cancellation receipt is guaranteed on evidence failure. Retained claims require reconciliation and must not be cleared to retry.

Actual delegated containment/abort, real-model supervision/startup, independent bilingual review and explicitly resumed final inference remain pending. Network-timeout cause, persistent approval restart/distributed behavior and application/private-staging acceptance remain open. No model/GPU/WSL startup, frozen input/threshold change, original service/configuration/credential/shared-state change, provisioning, deployment or merge. Overall release stays blocked. See [bridge architecture/operations](EXTERNAL-WATCHDOG-BRIDGE.md), [scope-drain validation](BRIDGE-SCOPE-DRAIN.md) and [owned-scope abort](CGROUP-ABORT-CANCELLATION.md).
