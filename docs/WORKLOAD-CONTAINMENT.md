# Owned workload containment foundation

`rehearsal.cgroup_workload.OwnedCgroupWorkload` implements one new-child containment lifecycle. It is **not integrated into the model runner**, has no CLI, and grants no model/host admission or release approval. Existing `OwnedVllm` remains the historical process-group implementation; do not treat it or this new component's tests as accepted model/descendant supervision.

## Implemented behavior

1. Require an existing, non-root delegated cgroup-v2 parent with writable memory/pids delegation already enabled. The component never enables parent controllers, changes parent limits, migrates existing processes or adopts an existing cgroup/PID.
2. Exclusively retain a claim, then a flushed/fsync-requested JSONL journal before creating its own fresh child scope. WSL paths must resolve under a `/mnt/<drive>/...` layout; the caller must verify this is the intended Windows-backed store. This layout check is not mount/failure-domain attestation.
3. Apply/read back explicit memory, zero-swap and task-count limits in that new scope. `pids.max` counts tasks, including threads, not just worker processes; the budget must account for runtime thread pools. A fixed isolated Python bootstrap moves only itself into the scope, emits a per-run receipt, then waits for a release token. The workload executable is not entered before that token. No shell is used.
4. Verify the newly returned child handle and sole initial scope membership before recording `containment-confirmed`. `release()` is a separate trusted-coordinator action; it first persists its request. It does **not** check host memory, observer liveness, authorization or readiness. A failed token write leaves release uncertain and cannot be retried as though nothing executed.
5. Cleanup obtains a direct-child wait receipt even after apparent exit, then invokes `cgroup.kill` only in the newly owned scope and waits for `cgroup.events` to report empty. It never signals a caller-supplied PID or unrelated group. Failed signal/wait, surviving members, invalid observations, uncertain creation or journal finalization retain the claim and refuse another attempt at that registry path.
6. Confirm scope removal and a durable final journal record, close owned streams, verify claim identity, and only then remove the claim. Each owner is one-shot. There is no automatic retry, recursive deletion or adoption/recovery of an uncertain claim.

The kernel documents inherited cgroup membership and [cgroup.kill/descendant handling](https://docs.kernel.org/admin-guide/cgroup-v2.html#core-interface-files). It also explains [delegation containment](https://docs.kernel.org/admin-guide/cgroup-v2.html#delegation-containment). A properly prepared delegated subtree/common-ancestor migration permission is required; a writable directory alone is insufficient. The supervisor should occupy a separate control leaf, with the workload in its own sibling scope under the prepared parent. This component does not set up that hierarchy. These are cooperative workload controls, not a sandbox against a privileged or same-delegation actor deliberately moving itself outside the owned scope.

Claim/journal directories are trusted private operator storage. All coordinators for this experiment must use the **same fixed claim path**; choosing another path bypasses that overlap registry. IDs/digests are correlation data, not authentication. No hostile-writer/file-replacement protection, exhaustive GPU-resource release, power-loss durability or WSL-restart survival is established. Cleanup waits can consume up to three configured wait intervals plus OS/filesystem overhead; blocked native operations are not hard real-time deadlines. [Python process semantics](https://docs.python.org/3.14/library/subprocess.html) also limit process-creation cancellation.

## What was tested

```bash
python -m unittest discover -s tests -p test_cgroup_workload.py -v
```

Twenty targeted tests passed in **0.325 s** on the existing WSL Python environment. Eighteen use simulated cgroup files/owned handles, including refusal, cancellation, uncertain creation/release, audit-write failure, stale ownership and surviving-population cases. Two exercise actual new **CPU** subprocess handshakes against fake membership files: no workload execution before release; EOF refuses execution; explicit release executes the CPU marker; owned child waits complete. These do not enforce kernel containment or test a model. Initial 12/19-test intermediate runs also passed; no pre-fix real-model failure is claimed.

A native **read-only** check of the existing WSL process scope refused it as an eligible delegated parent, with `ValueError`; it created no claim/journal/cgroup and invoked no prepare/release/abort. [Source hashes, tests and preservation](../evidence/workload-containment-foundation-2026-12-14.json). The current machine has no accepted writable delegated scope, so no real cgroup kill or model startup was attempted. CPU test success cannot establish production/model supervision acceptance.

## Remaining executable integration

The [CPU-only external watchdog and helper bridge](EXTERNAL-WATCHDOG-BRIDGE.md) now implement that orchestration path for fixed CPU timer/descendant scenarios, with source/nonce-pinned owned observation, same-snapshot physical-memory checks and conservative cleanup. A native cross-OS preflight was refused before any workload release; this is not kernel/model acceptance. The helper has no model command. The [fixed descendant software scenario](CPU-DESCENDANT-SCENARIO.md) has separate local process/simulated checks. Before model-runner integration, verify the delegated CPU descendant trial and implement a separately reviewed model-specific admission/readiness/resource contract. A PID/Boolean copied from a file is not liveness proof, and the primitive alone cannot approve admission.

Actual kernel membership, descendants across session changes, empty-scope cleanup and fault behavior then need a delegated CPU trial. Model host-memory peak/budget, pinned-runtime startup, actual abort/recovery, and postflight resource accounting remain pending. The [bounded experiment proposal](BOUNDED-STARTUP-EXPERIMENT.md) specifies prerequisites; it is not authorization to execute them. Frozen held-out inference and independent review are unchanged.


[Cancellation during owned-scope abort](CGROUP-ABORT-CANCELLATION.md) now attempts owned-scope cleanup after handled child-cleanup cancellation, retains uncertain receipts/claims and re-raises the original interrupt after releasing the lock. Two pre-fix failures are preserved; native Windows verification passes 101 tests with 30 Linux-only skips. Actual delegated containment and real-model supervision remain unaccepted.


[Uncertain cgroup creation](CGROUP-CREATION-UNCERTAINTY.md) now retains the claim when directory creation may have occurred without an ownership receipt. Unknown scopes are not adopted/removed or called empty; known owned cleanup and exclusive-refusal behavior remain. Two pre-fix failures are retained; Windows selection passes 137 tests with 32 platform skips. These are ordinary filesystem fault fixtures, not kernel/model acceptance.


[Startup pipe cleanup](STARTUP-PIPE-CLEANUP.md) independently attempts remaining descriptors, preserves primary failure/cancellation and avoids retrying an uncertain write close by number. Unconfirmed closure retains the claim. Two pre-fix failures are retained; Windows selection passes 144 tests with 32 platform skips. New cases use simulated descriptors/factories, not real pipes or kernel/model acceptance.
