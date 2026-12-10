# Owned workstation runtime lifecycle

Development, final evaluation and serving/restart runners share `OwnedVllm`. Previously calling `start()` again could replace the first process handle and log before cleanup, leaving the earlier child outside that object's tracked handle. A mocked duplicate-start test first failed because no refusal occurred. A new helper using an existing work directory also opened `vllm-start-1.log` with truncating mode, potentially destroying earlier startup evidence.

## Sequential ownership

`start()` now refuses when a startup/stop is in progress, a process handle is retained or an attempt log remains open. `stop()` refuses during another lifecycle operation. The flags are reserved before the first await and cleared in `finally`, covering exceptions and observed cancellation in one event loop. Refusal precedes new file/process/signal actions for that overlapping call. Existing sequential usage remains `await start()`, evaluate, `await stop()`, then restart if required.

A failed spawn may leave a log open; call `stop()` to close it before retrying. An exited child still requires explicit cleanup before another start. A failed stop keeps retained handles rather than claiming cleanup succeeded; a caller can retry cleanup after resolving the failure. Once cleaned, repeated `stop()` remains safe. To stop during startup, cancel and await the startup task first, then call `stop()`; an overlapping stop is a refusal, not an interrupt or wait queue. The existing runners already finalize after their awaited startup returns or propagates cancellation.

Startup logs use exclusive creation (`x`). An existing filename raises `FileExistsError` before spawning and keeps its bytes. Use a new work directory per attempt; successful restarts of the same object use successive log names. A log filename allocation can consume a start number even when exclusive creation fails. Cache/directory preparation may precede that failure. This is log preservation, not a directory lock or a reservation of GPU resources.

## Reproduce software checks

```bash
python -W error::RuntimeWarning -m unittest discover -s tests -p test_owned_vllm.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1 / block; no final held-out inference occurs.
```

Seven tests use temporary logs, a mocked subprocess factory, fake process handles, mocked HTTP readiness and mocked `killpg`. They cover duplicate starts, overlapping start/stop, overlapping stop/start, failed spawn cleanup, prior-log preservation, readiness cancellation/restart and stop-failure cleanup retry. No real child is spawned or signalled, no vLLM is loaded, and no GPU or service recovery measurement is made. The before-fix reproduction used the same mocks; it is not an observed leaked process in the original GPU run.

## Limits and acceptance

These are in-process guards for one helper on one event loop, not thread/multiprocess coordination, proof of OS process identity, a worker inventory or a guarantee all descendants have stopped. Existing signal/wait deadlines are unchanged. Cancellation while the OS/subprocess factory is creating a child before returning its handle remains an unresolved ownership window; abrupt host loss and repeated hard interruption are not covered. An error during cleanup still requires investigation. Existing live services are not discovered or stopped by these tests.

Frozen quality settings, prompts, policy, corpus and pending review remain unchanged. Historical GPU measurements are not rerun or rewritten. Independent held-out review/final inference, real-model staged recovery, ingress/database/full-service recovery and enterprise acceptance remain open. [Measured scopes](EVIDENCE-INDEX.md) · [Development failure retention](DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts) · [Private staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).
