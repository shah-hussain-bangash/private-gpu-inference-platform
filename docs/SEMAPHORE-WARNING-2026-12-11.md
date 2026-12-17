# Semaphore warning investigation — 11 December 2026

Later evidence: an [instrumented owned-GPU follow-up](WORKER-SEMAPHORE-TRACE-2026-12-11.md) identifies the progress-bar lock and successful tracker unlink in one new run. The CPU-only investigation below remains historical evidence; it cannot identify the earlier GPU resources or explain their finalization.

The [real GPU repeat](WORKSTATION-REPEAT-2026-12-11.md) retained three one-semaphore shutdown warnings. **Their actual vLLM unregister/shutdown cause remains unresolved.** This follow-up makes the interpretation more precise: a warning alone does not demonstrate a persistent visible named-semaphore leak. It does not close quality, cleanup or production acceptance.

[Controlled CPU observation](../evidence/semaphore-warning-observation-2026-12-11.json) · [reproduction script](../evidence/semaphore-warning-replay-2026-12-11.py) · [hashes and private-log aggregate review](../evidence/semaphore-warning-provenance-2026-12-11.json).

## What was inspected

The installed model interpreter is Python 3.12.16. Its `multiprocessing.resource_tracker` source emitted the count warning at line 279, then called the registered cleanup function at line 290; the semaphore cleanup function is `sem_unlink`. The exact installed source SHA-256 is recorded in the observation. This source inspection occurred after the GPU run, not as an instrumented trace of its tracker calls.

All three private owned-worker logs contained one count warning each, with no named-resource cleanup-error line observed. Raw logs remain private; the publication contains only basenames, hashes and counts. The subsequent CPU observation saw zero `/dev/shm` entries before its child started. These are namespace/time-specific observations, not exhaustive resource or OS identity verification.

## Controlled CPU counterexample

The reproduction used the same interpreter and one newly created CPU child. The child created its own named spawn-context semaphore, reported its private identity only to the parent, then deliberately used `os._exit(0)` to bypass finalizers. Its own tracker emitted one warning and attempted automatic cleanup. The parent did not call `sem_unlink`, delete shared-memory entries or enumerate/signal existing services. Only the newly created fixture PID has fallback termination.

| Observation | Result |
| --- | --- |
| Visible entries / named semaphores before | 0 / 0 |
| Known fixture name visible while child waits | Yes; namespace counts 1 / 1 |
| Main child exit | 0, deliberately abrupt fixture exit |
| Reported warning count | One semaphore |
| Named cleanup-error lines observed | 0 |
| Known fixture name after output collection/final snapshot | Absent |
| Visible entries / named semaphores afterward | 0 / 0 |
| Parent manual unlink calls | 0 |
| Phase bounds | Five seconds per child read/communication/wait; not service RTO measurements |

This demonstrates the controlled condition **warning plus disappearing named resource**, consistent with the installed automatic-cleanup code. It is not a reproduction of the actual vLLM cause: deliberate `os._exit` is a different workload/shutdown path. The prior GPU run did not capture semaphore identities, so this later fixture cannot retroactively prove that each of its named resources was successfully unlinked.

## Conclusions and remaining work

- Keep all three original GPU warnings. No warning filter, interpreter/package patch or shutdown strategy was changed.
- The inspected namespace had no visible named-semaphore residue at the recorded times. Other namespaces, unnamed resources, arbitrary descendants and future runs are outside this observation.
- Why vLLM shutdown left a registered resource, and the exact original semaphore identities/unlink outcomes, remain unknown. A future approved diagnostic would need per-owned-run registration/unregistration/cleanup correlation and an ownership-preserving shutdown comparison; the current counterexample does not justify changing signal behavior or deleting resources.
- No model, GPU, gateway or inference was run in this follow-up. The December 11 quality, serving, restart and cost findings are unchanged. Independent held-out review/final inference and private staging/enterprise acceptance remain pending.

## Reproduce locally

Use the installed model interpreter to match the recorded stdlib, an existing private output directory and a new filename. The script is POSIX/WSL only, creates one disposable CPU semaphore, retains aggregate/hashed identities and refuses to overwrite an earlier report.

```bash
/path/to/model-runtime/bin/python evidence/semaphore-warning-replay-2026-12-11.py \
  --output /existing/private-output/semaphore-observation-unique.json
```

Expected exit 0 means only that this controlled condition was demonstrated; it is not a release gate. Counts/identities/timestamps can vary between runs. Inspect `condition_demonstrated`, the known-name presence fields, warning/cleanup-error counts and phase outcome. Exact observation/code hashes and the installed tracker source hash are in the linked artifacts; hashes are consistency records, not independent attestation.
