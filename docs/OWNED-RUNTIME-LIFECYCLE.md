# Owned workstation runtime lifecycle

Development, final evaluation and serving/restart runners share `OwnedVllm`. Previously calling `start()` again could replace the first process handle and log before cleanup, leaving the earlier child outside that object's tracked handle. A mocked duplicate-start test first failed because no refusal occurred. A new helper using an existing work directory also opened `vllm-start-1.log` with truncating mode, potentially destroying earlier startup evidence.

## Sequential ownership

`start()` now refuses when a startup/stop is in progress, a process handle or creation task is retained, or an attempt log remains open. `stop()` refuses during another lifecycle operation. The flags are reserved before the first await and cleared in `finally`, covering exceptions and observed cancellation in one event loop. Refusal precedes new file/process/signal actions for that overlapping call. Existing sequential usage remains `await start()`, evaluate, `await stop()`, then restart if required.

A failed spawn may leave a log open; call `stop()` to close it before retrying. An exited child still requires explicit cleanup before another start. A failed stop keeps retained handles rather than claiming cleanup succeeded; a caller can retry cleanup after resolving the failure. Once cleaned, repeated `stop()` remains safe. To stop during startup, cancel and await the startup task first, then call `stop()`; an overlapping stop is a refusal, not an interrupt or wait queue. The existing runners already finalize after their awaited startup returns or propagates cancellation.

Startup logs use exclusive creation (`x`). An existing filename raises `FileExistsError` before spawning and keeps its bytes. Use a new work directory per attempt; successful restarts of the same object use successive log names. A log filename allocation can consume a start number even when exclusive creation fails. Cache/directory preparation may precede that failure. This is log preservation, not a directory lock or a reservation of GPU resources.

## Reproduce software checks

```bash
python -W error::RuntimeWarning -m unittest discover -s tests -p test_owned_vllm.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_owned_spawn_cleanup.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1 / block; no final held-out inference occurs.
```

Fourteen tests use temporary logs, a mocked subprocess factory, fake process handles, mocked HTTP readiness and mocked `killpg`. They cover the original lifecycle/cancelled-creation cases plus confirmed exit after escalation, retained handles when post-kill exit is unconfirmed, and process-group disappearance during escalation. No real child is spawned/signalled by this mock suite. Duplicate-start, cancelled-creation and missing post-kill-deadline reproductions first failed before their fixes; they are not observed leaks/hangs in original GPU runs.

## Cancellation before handle delivery

Process creation is now retained as a shielded task owned by the helper. Cancelling the caller propagates promptly but does not cancel/discard that task. After cancelling and awaiting `start()`, call `stop()` as before: cleanup waits for the factory's eventual result, adopts the returned process handle and then applies the existing signal/wait flow. A second start remains refused while a creation task or handle is retained. Cancellation during this wait preserves the task/log for a later cleanup attempt rather than claiming the child stopped.

Late factory errors are retained as outcome data until observed, then re-raised through the start/cleanup path. This avoids raw error messages being emitted by a cancelled shield's event-loop diagnostic handler. A test initially exposed that diagnostic before the outcome wrapper was added; it now asserts the loop receives no unobserved-error diagnostic. Direct callers still receive exceptions, and vLLM startup logs are not a general redaction boundary.

If a deferred factory fails or cancels without ever returning a usable handle, cleanup fails and retains the attempt rather than guessing a PID or claiming success. Investigate before a new run. Waiting for a non-returning factory is not given a new timeout: discarding it on timeout would recreate the ownership loss. The existing SIGTERM wait is retained; post-kill confirmation is now bounded as described below. Hard interruption/host loss or a factory that never supplies a handle remain open limits.

Two separate POSIX/WSL tests use **real disposable CPU Python children**, replacing the model command with bounded sleepers in their own new sessions/process groups. Both cancel before handle delivery, then adopt and reap the known child. The original case verifies SIGTERM exit. The second installs a SIGTERM-ignore handler, writes a readiness marker, then verifies SIGKILL exit after escalation. Creation/cleanup assertions have three-second fixture deadlines. The escalation fixture temporarily uses 0.05/1-second TERM/KILL waits to exercise the mechanism; default 30/10-second values are separately asserted by mocks. These are fixture settings/bounds, not service RTO measurements or quality thresholds. Fallback cleanup uses only test-owned PIDs; no existing services are enumerated/signalled, vLLM/GPU/gateway is not run, and no inference recovery is measured. Both fixtures are explicitly skipped on non-POSIX systems.

## Confirming exit after escalation

The helper retains its existing 30-second wait after SIGTERM. If that wait expires, it sends SIGKILL and now waits at most 10 seconds for the process handle to confirm exit. Previously this final wait had no deadline. A mock reproduced the missing bounded-wait path before the change; it does not claim an observed hung GPU worker.

If exit is still unconfirmed, `TimeoutError` propagates while the process/log handles remain retained and replacement start stays blocked. The lifecycle-operation flag is cleared so cleanup can be retried after investigation. A successful kill signal alone is not a cleanup-success claim. If the process group disappears between TERM timeout and SIGKILL, `ProcessLookupError` is tolerated but the handle must still confirm exit within the post-kill wait before handles/logs are cleared.

These are separate await bounds for an adopted child, not a universal 40-second shutdown guarantee. Scheduling, signalling, pending creation and other OS/runtime failure modes can delay cleanup. The new 10-second bound is an engineering cleanup safeguard, not a change to the frozen quality policy or the existing 60-second inference-restart objective. No default was shortened to make a model/release pass. Arbitrary descendants and general OS process identity remain outside this check.

## Limits and acceptance

These are in-process guards for one helper on one event loop, not thread/multiprocess coordination, general proof of OS process identity, a worker inventory or a guarantee all descendants have stopped. The controlled CPU fixture demonstrates adoption after caller cancellation when creation eventually returns a handle; it does not establish handling of a non-returning/failed factory, hard host loss, arbitrary runtime descendants or real-model recovery. An error during cleanup still requires investigation. Existing live services are not discovered or stopped by these tests.

Frozen quality settings, prompts, policy, corpus and pending review remain unchanged. Historical GPU measurements are not rerun or rewritten. Independent held-out review/final inference, real-model staged recovery, ingress/database/full-service recovery and enterprise acceptance remain open. [Measured scopes](EVIDENCE-INDEX.md) · [Development failure retention](DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts) · [Private staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

The [11 December instrumented owned-worker diagnostic](WORKER-SEMAPHORE-TRACE-2026-12-11.md) used this lifecycle unchanged. One progress-bar-lock registration survived to tracker cleanup; its existing unlink returned and the name disappeared. The separate executor lock unregistered during initialization. No signal-policy change follows; the causal finalizer decision and all-resource cleanup remain unverified.
