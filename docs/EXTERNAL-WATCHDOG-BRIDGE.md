# External Windows watchdog and CPU-only Linux helper

The new `CpuWatchdog` coordinates a native Windows host observer and a newly owned WSL helper through bounded private pipes. **The helper accepts only fixed CPU timer/descendant scenarios; see the [descendant implementation and evidence](CPU-DESCENDANT-SCENARIO.md). There is no model command, arbitrary-command field, network listener or existing-PID adoption.** Existing model runners and frozen quality inputs remain unchanged. This implements the CPU bridge; it is not real-model supervision or admission acceptance.

## Implemented controls

- The coordinator checks the [already-running distro inventory](https://learn.microsoft.com/en-us/windows/wsl/basic-commands#list-installed-linux-distributions) before claiming ownership and refuses a distro observed stopped. It invokes no WSL lifecycle or cgroup-parent configuration command. Inventory and launch are not an atomic instance lease; an operator-reserved stable running instance is required.
- An exclusive fixed Windows-side claim blocks another attempt at that registry path. Fresh journal/log paths must be outside the checkout. All coordinators for the same fixture family must share that fixed claim path; choosing a new path bypasses the registry. Paths and files are trusted operator storage, not a hostile-writer security boundary.
- The parent pins the observer's nonce before creation and the monitor source SHA-256. The optional `--run-id` is correlation metadata, not authentication; default observer behavior remains compatible. Owned process-handle liveness, run/source/floor/age checks and physical-memory checks use the same hashed journal snapshot. No observation reserves memory or grants model permission.
- The parent owns a new WSL launcher, verifies the helper source-bundle digest and CPU-only hello, and records helper Python version. Nonces, sequence numbers, strict finite/unique-key JSON and 4 KiB frames bind each private request/response. Only one request may be outstanding. A held in-flight request must be drained before abort; an unconfirmed response prevents reuse.
- Preparation uses the existing [owned cgroup primitive](WORKLOAD-CONTAINMENT.md); helper/contained-scope IDs are linked before release. The coordinator checks host freshness before and during RPC waits and immediately before release, and persists the CPU-only release decision first. Runtime source metadata is consistency evidence, not independent binary/writer attestation.
- Helper inactivity expires its three-second cooperative lease; the helper has a 45-second session budget. EOF, handled termination and lease expiry attempt owned-scope cleanup. Only a fixed 1–30-second timer or 2–30-second session-changing descendant scenario, explicit memory cap (64 MiB–2 GiB), zero swap and 2–32 tasks including threads are supported. There is no model-mode fallback.
- Breach/staleness, observer loss, helper failure, deadline, cancellation and nonzero CPU exit remain failures/cancellations. Cleanup always attempts both owned resources. Normal confirmation requires remote cleanup/exit replies, launcher wait, reader/pipe closure, observer wait, journal persistence and matching fixed-claim identity. Launcher disappearance alone cannot establish remote cleanup; uncertainty retains the claim. Cancellation is re-raised after cleanup attempts.

The [Python subprocess API](https://docs.python.org/3.14/library/subprocess.html) and OS/filesystem calls can stall; these cooperative budgets are not hard real-time deadlines. Watchdog checks occur between native calls and while awaiting RPC replies, not inside an uninterruptible process-creation/write syscall. Abrupt helper kill, VM loss and host failure are not accepted recovery scenarios. A retained claim/prefix means manual reconciliation, never permission to adopt an old PID or automatically retry. `cleanup-observed` in the journal alone is not a final passing attempt or release approval.

## Observed native preflight — 14 December 2026

At approximately **11:41 Dubai / 07:41 UTC**, a native Windows coordinator launched its own observer and CPU-only helper in the already-running Ubuntu distro. The deliberately non-delegated root scope `/sys/fs/cgroup/.` was refused before cgroup/worker creation or release:

| Observation | Result |
| --- | --- |
| Primary execution | **Failed**, phase `prepare`, helper `ValueError`; preserved rather than relabelled as completed |
| Workload release | Not requested; no Linux workload claim/journal appeared |
| Helper | Bundle-checked hello; reported Python 3.14.4; remote no-workload cleanup/exit replies and owned launcher wait confirmed |
| Observer | Caller-pinned nonce/source, fresh commit and physical-memory checks; owned observer wait confirmed |
| Fixed coordinator claim | Cleared only after confirmed cleanup; no overlap was attempted |
| Journal | Four coordinator events; observer retained header + one sample, no terminal, correctly **incomplete** after owned termination |
| Coordinator interval | 0.338171 seconds after claiming; excludes initial inventory query/harness and is **not** inference latency or recovery RTO |
| Stderr | Both private logs empty; only digests/counts published |
| Model / actual cgroup containment | Zero model requests; no model start, cgroup write or kernel-containment test |

[Exact aggregate](../evidence/watchdog-bridge-native-2026-12-14.json), [coordinator journal](../evidence/watchdog-bridge-coordinator-2026-12-14.jsonl), [observer prefix](../evidence/watchdog-bridge-observer-2026-12-14.jsonl), and [source/evidence/test provenance](../evidence/watchdog-bridge-provenance-2026-12-14.json) retain that failed preflight. The observer's 1 MiB commit/physical floors were explicit CPU observation demonstrations, **not validated model-safe budgets**. No pressure was injected. Source was uncommitted at observation time; exact executed file hashes are retained and verified against the published bytes. No clean measured-Git revision or independent execution attestation is claimed.

## Reproduce software checks

```bash
python -m unittest discover -s tests -p test_workload_watchdog.py -v
python -m unittest discover -s tests -p '*host_monitor*.py' -v
python -m unittest discover -s tests -p test_cgroup_workload.py -v
```

Linux: **32 new tests passed in 2.105 s**, with six real CPU-only private-pipe cases and 26 pure/simulated cases. These native pipe cases do not prepare a real cgroup. Existing monitor/guard tests **27/27 in 0.052 s** and containment tests **20/20 in 0.313 s** passed. Windows: the same new suite ran 32 tests in **0.281 s**, 22 passed and ten Linux-only cases skipped. Separate native preflight evidence above covers the actual Windows observer/WSL channel; these scopes are not pooled as model or kernel acceptance. Project lint passed; full publication CI/tested revision are recorded in draft PR #19.

An operator can reproduce the **refusal-only** native check from a Windows checkout using an existing private folder, the existing approved non-model Python path and one fixed CPU-fixture registry path:

```python
import json
import os
from pathlib import Path
from rehearsal.workload_watchdog import CpuAttempt, CpuWatchdog

folder = Path(os.environ["PRIVATE_CPU_FIXTURE_DIR"]).resolve()
config = CpuAttempt(
    distro="Ubuntu", linux_python=os.environ["APPROVED_LINUX_PYTHON"],
    delegated_parent="/sys/fs/cgroup/.",  # Deliberate root refusal; never a delegated workload scope.
    claim=Path(os.environ["CPU_WATCHDOG_FIXED_CLAIM"]).resolve(),
    journal=folder / "coordinator-fresh.jsonl", observer_journal=folder / "observer-fresh.jsonl",
    duration_seconds=1, memory_bytes=128*1024**2, pids=8,
    commit_floor_mib=1, physical_floor_mib=1,
)
print(json.dumps(CpuWatchdog(config).run(), indent=2))
```

Do not overwrite an earlier journal or clear an uncertain claim to rerun. An unavailable running distro or missing first observation also refuses execution; retain its actual phase/result. Real delegated workload trials require separate authorization and reviewed resource/abort criteria.

## Next complete deliverable and open acceptance

The [fixed session-changing descendant scenario](CPU-DESCENDANT-SCENARIO.md) is implemented and has local CPU/simulated receipt evidence. Next run the [delegated Phase A trial](BOUNDED-STARTUP-EXPERIMENT.md) with an authorized operator-provided hierarchy. Native process lifetime and simulated cleanup cannot substitute for that kernel proof. Kernel membership/abort, loss under an actual workload and WSL-failure-domain recovery remain unaccepted.

Model support/admission is deliberately absent. It needs reviewed host/GPU budgets, pinned model/runtime identities, verified kernel containment, interruption reconciliation and a separately reviewed bounded startup. Independent labels/final held-out inference remain pending at the owner's instruction. Routing/NAWA, actual release enforcement/recovery, private staging and matched cost acceptance remain open in the [capability matrix](CANDIDATE-CAPABILITY-MATRIX.md).


[CPU watchdog finalization](WATCHDOG-FINALIZATION.md) now attempts every owned file close after journal/write/close failure or cancellation while retaining the blocking claim on uncertainty. Three pre-fix failures are retained; native Windows verification passes 68 tests with ten Linux-only skips. This does not accept real-model supervision or staging.


[Interrupted helper scope validation](BRIDGE-SCOPE-DRAIN.md) applies normal scope checks while draining pending replies. Late preparation binds cleanup to the same scope; invalid or changed identities remain unconfirmed. Five pre-fix failures are retained; native Windows verification passes 77 tests with ten Linux-only skips. No real-model or kernel-containment acceptance is implied.


[Cancellation during owned-scope abort](CGROUP-ABORT-CANCELLATION.md) now attempts owned-scope cleanup after handled child-cleanup cancellation, retains uncertain receipts/claims and re-raises the original interrupt after releasing the lock. Two pre-fix failures are preserved; native Windows verification passes 101 tests with 30 Linux-only skips. Actual delegated containment and real-model supervision remain unaccepted.


[Cancellation during CPU bridge cleanup](BRIDGE-CLEANUP-CANCELLATION.md) now attempts owned launcher wait and independent pipe closure after handled cancellation, preserves the first interrupt and never caches cancelled cleanup as success. Two pre-fix failures are retained; native Windows verification passes 109 tests with 30 Linux-only skips. Actual remote-scope/model acceptance remains pending.


[Native observer stop correctness](OBSERVER-STOP-CORRECTNESS.md) separates signal, wait and parent-log cleanup while preserving uncertainty/cancellation. Three pre-fix failures are retained; Windows selection passes 118 tests with 30 Linux-only skips. Two real owned read-only observers stopped in 0.002707 s normally and 3.012577 s with injected cancellation/timeout/kill. These are observer intervals, not model or service recovery acceptance.


[CPU helper cleanup lifecycle](HELPER-CLEANUP-LIFECYCLE.md) refuses prepare/release after cleanup starts, even if cleanup is empty, unconfirmed, failed or interrupted. Abort/exit receipt handling and explicit cleanup retry remain available. Two pre-fix failures are preserved; Windows selection passes 124 tests with 31 platform skips. Linux pipe/CI results are separately source-bound; no model or kernel acceptance is implied.


[Guarded helper finalization](HELPER-FINALIZATION.md) forces nonzero exit after final cleanup failure/unconfirmed status and attempts sanitized phase/primary-error reporting. Two pre-fix boundary failures are retained; Windows selection passes 131 tests with 32 platform skips. The Linux no-workload child-process fault check is separately source-bound in CI; no model/kernel or recovery acceptance is implied.


[Uncertain cgroup creation](CGROUP-CREATION-UNCERTAINTY.md) now retains the claim when directory creation may have occurred without an ownership receipt. Unknown scopes are not adopted/removed or called empty; known owned cleanup and exclusive-refusal behavior remain. Two pre-fix failures are retained; Windows selection passes 137 tests with 32 platform skips. These are ordinary filesystem fault fixtures, not kernel/model acceptance.


[Startup pipe cleanup](STARTUP-PIPE-CLEANUP.md) independently attempts remaining descriptors, preserves primary failure/cancellation and avoids retrying an uncertain write close by number. Unconfirmed closure retains the claim. Two pre-fix failures are retained; Windows selection passes 144 tests with 32 platform skips. New cases use simulated descriptors/factories, not real pipes or kernel/model acceptance.
