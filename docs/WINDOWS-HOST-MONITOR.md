# Windows host-memory journal

The [CPU-only external watchdog bridge](EXTERNAL-WATCHDOG-BRIDGE.md) can now supply a preselected `--run-id` nonce to the native observer. Default standalone behavior still generates one. The guard's optional `minimum_physical_mib` checks physical availability in the same captured/hashed snapshot as commit/freshness; the default contract and retained historical journals stay unchanged. Neither feature grants model admission or authenticates a writer. Actual native bridge observation/refusal is recorded separately from earlier observer/timer trials.

This standalone observer runs with native Windows x64 Python, outside WSL. It records host commit and physical-memory points to an exclusive, append-only JSONL file outside the checkout. Each record is flushed and `fsync` is requested before continuing. It launches or terminates no workload, changes no system setting, and cannot approve GPU startup or release. [Reason for the control](WORKSTATION-INTERRUPTION-2026-12-11.md#host-event-follow-up).

## Run a bounded observation

From the checkout in a **Windows** terminal, using a fresh private path whose parent already exists:

```powershell
python -m rehearsal.windows_host_monitor --output ..\..\outputs\host-monitor-distinct-attempt.jsonl --samples 20 --interval 1 --minimum-headroom-mib 1024
```

The example's 1,024 MiB floor is an explicit **observation demonstration bound**, not a validated host-memory admission budget for Qwen/vLLM. No default model-safe threshold is provided. Define an appropriate separate operational budget before any future GPU workload; frozen quality/model settings stay unchanged. A completed observation does not reserve capacity or authorise that workload.

The monitor reads Microsoft's [`GetPerformanceInfo`](https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getperformanceinfo) through the fixed System32 library. It converts the page counts in [`PERFORMANCE_INFORMATION`](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-performance_information) to bytes using the reported page size. Commit limit is contemporaneous and may change; physical availability is a separate quantity. No GPU/runtime/model library is loaded. Library bytes are not independently attested.

| Exit | Meaning |
| --- | --- |
| 0 | Requested samples retained and terminal observation recorded; no workload/release authority |
| 1 | A measured point fell below the explicit floor; observation stopped, no workload was signalled |
| 2 | Measurement, configuration, storage or inspection failed; inspect retained prefix |
| 130 | Keyboard interruption; a cancellation terminal may exist, but interruption during writing can leave an incomplete prefix |

Samples are limited to 1–3,600, interval 0.1–60 s, with at most one hour of planned sleeps. Query, OS scheduling and flush overhead are additional; this is not a hard wall-clock deadline. A stalled native call/storage operation can also delay the observer. There is no background scheduler, automatic retry, model launch, process kill, WSL restart or configuration adjustment.

## Inspect a retained prefix

```powershell
python -c "from rehearsal.windows_host_monitor import inspect_journal; import json; print(json.dumps(inspect_journal(r'..\..\outputs\host-monitor-distinct-attempt.jsonl'), indent=2))"
```

Inspection accepts a valid complete-record prefix with a torn final line as **incomplete**. It checks finite/unique-key JSON, sample ordering/counts, derived headroom and terminal semantics; it does not authenticate the writer or turn observations into a release gate. No terminal, a partial tail, an invalid sequence or a write failure can be labelled successful completion. A prefix with no complete header is invalid, not a recovered session.

The header binds the exact monitor-source SHA-256. Published records contain scalar memory values and timestamps, not host names, process IDs, VM IDs or paths. Logs should still use private storage. Fresh exclusive files prevent overwrite, and the shared report-path checker rejects storage inside the source checkout under the observed layout. This does not reserve filenames against all hostile filesystem races or protect against external file edits.

Flush/fsync requests improve retained evidence but do not guarantee power-loss durability, continued operation across Windows host failure or immunity to disk errors. The observer lives outside the WSL failure domain; actual survival of another WSL restart has not been tested. It also does not capture process/VM attribution, independently verify model descendants, enforce admission/abort against a model supervisor, or measure service recovery.

## Verification scope

### Live freshness signal — 12 December 2026

New monitor journals use protocol v2: a random per-run correlation ID appears in every record, with the measurement-start UTC time on each sample. Protocol-v1 journals remain readable for historical replay; they cannot satisfy the new live signal. Old evidence is not rewritten.

`rehearsal.host_monitor_guard.assess` reads one bounded byte snapshot and requires the caller's pinned run ID, implementation SHA-256, observation floor, maximum measurement age and owned-observer liveness. A current signal also requires a complete sample, consistent UTC clock ordering, no partial tail/error/breach, remaining sample budget and no terminal record. Query-start age is used so a delayed query cannot look fresh merely because its later write is recent. Missing, stale, future-dated, mixed-run, policy/source-mismatched or terminal observations return `hold`.

The only positive signal is `current-within-observation-bound`, with **no workload or release authority**. The caller must obtain liveness from its own process handle; a PID or Boolean copied from a journal is not ownership proof. Correlation IDs/source hashes do not authenticate a writer or prevent edits/replay by a party controlling the file. Strict clocks can conservatively hold after clock adjustments; there is no clock-synchronisation or distributed-lease claim. Maximum-age and floor inputs require a separately validated model contract before use with real inference.

The guard never launches/stops a process. Any fixture coordinator using its signal must separately own, bound and retain cleanup of its disposable children. Production model admission/abort integration and survival of another WSL/host loss remain unaccepted.

The local `rehearsal.owned_cpu_fixture.OwnedCpuTimer` is a separate single-attempt fixture owner. It launches only an isolated Python timer (1–60 s), with no PID adoption or arbitrary-command parameter, and uses a fresh outside-checkout log. It waits even when the child already appears exited, escalates a timed-out termination once to kill, and retains the handle/log when cleanup is unconfirmed. Explicit later cleanup can retry that same handle; no automatic new attempt is started. A factory error with no returned handle remains spawn-uncertain and blocks another start on that owner. Each new attempt needs a new owner/fresh log; `ownership_clear` describes retained handles, not permission to overwrite an existing log.

Its cleanup result compiler cannot label a completed fixture successful while any cleanup is unconfirmed, and preserves prior failure/cancellation. Interrupted waits retain the original exception and owned state. These Python wait receipts are not exhaustive descendant/resource proof. The owner controls only the disposable CPU timer and is not a model/gateway supervisor or a way to adopt existing services. Cleanup wait limits exclude OS scheduling/call stalls and are not hard wall-clock guarantees.

The result binds the exact journal snapshot SHA-256 and check time. It is a point-in-time signal: the observer or available memory can change immediately afterward. A real supervisor still needs continuous checks, owned-process lifecycle handling, a validated budget and accepted abort behavior. This helper is not an atomic capacity reservation or a distributed lease.

#### Owned timer cleanup fixtures — 12 December

At **09:29:11–09:29:13 Dubai / 05:29:11–05:29:13 UTC**, two native Windows/Python 3.14.8 fixtures used clean implementation `63d30d32917dbf3d8fe4cfc5a78826ce47643da6`. [Exact report](../evidence/owned-cpu-trial-2026-12-12.json) · [Source/evidence hashes and verification](../evidence/owned-cpu-provenance-2026-12-12.json).

| Case | Observed cleanup | Scope |
| --- | --- | --- |
| Guard held an active owned timer | The new observer exited; its still-fresh prefix held. `OwnedCpuTimer` requested termination of its fixed 30 s timer, obtained a wait receipt, closed its log and cleared retained ownership. Observer cleanup was also confirmed. | Newly owned CPU timer/observer only; no existing service/model was signalled |
| Already-exited timer | A fixed 1 s timer exited 0; cleanup still called wait, requested no termination/kill, closed its log and cleared retained ownership. | Confirms Python wait-return handling, not independent native syscall/resource tracing |

Both final fixture statuses were completed only after all required cleanup results were confirmed. Both private timer logs were empty; raw payloads remain private. The first check/timer-cleanup interval was 0.003656 s after observer exit; the natural-timer case took 1.511294 s including its deliberate sleep. These are fixture lifecycle intervals, not inference latency, service RTO or SLO. The [observer prefix](../evidence/owned-cpu-guard-held-owned-timer-2026-12-12.jsonl) remains correctly incomplete because the observer was deliberately stopped. The [exact coordinator](../evidence/owned-cpu-harness-2026-12-12.py) is workstation/source-pinned; do not run it from the archive in place or adapt it to signal existing processes.

Eleven new fake-handle tests cover failed signal/wait/log closure, timeout escalation, interrupted waits, uncertain creation, overlap, exclusive logs and result classification. These are **simulated failure controls**, not native OS failure observations; both native cases had successful cleanup. Targeted Windows controls passed in 0.020 s, and full Linux regression ran **416 tests in 211.568 s**, 415 passed and one isolated-PostgreSQL skip. Exact tested source/test bytes were committed as `63d30d3` immediately afterward. Project lint passed. Asyncio slow-task messages and SQLite ResourceWarnings were observed without a new leak/root-cause diagnosis.

Archived harness lint and 555 documentation links passed. Three evidence/harness hashes, four implementation/test hashes, 56 prior artifact hashes and four frozen inputs were checked. Both guard signals and both fixture classifications replay from the retained clocks/results; replay does not repeat native cleanup or establish current liveness. Historical consistency and the earlier strict startup decision still reproduce block. Publication CI/tested revision are recorded separately in draft PR #19. No GPU/model request, WSL restart, service-recovery trial, label approval, configuration/credential change or existing-service signal occurred. This CPU-only owner and trusted-result compiler do not accept real-model admission/abort, host-memory budget, exhaustive descendant cleanup or WSL-failure-domain recovery.

```bash
python -m unittest discover -s tests -p '*host_monitor*.py' -v
python -m unittest discover -s tests -p test_owned_cpu_fixture.py -v
```

#### Windows freshness fixtures — 12 December

Two native Windows host-observation/CPU-control fixtures ran at **09:07:35 Dubai / 05:07:35 UTC**, with clean source `5d8cc0d8225dec2c6de2a212eeaaaafa5a24a780` and Python 3.14.8. [Exact fixture report](../evidence/host-guard-trial-2026-12-12.json) · [Hashes, compatibility and verification](../evidence/host-guard-provenance-2026-12-12.json).

| Fixture | Observed signal/action | Limit |
| --- | --- | --- |
| [Owned observer loss](../evidence/host-guard-owned-observer-loss-2026-12-12.jsonl) | Initial bound prefix current; after terminating only the new observer, identical still-fresh bytes returned `hold` for unconfirmed running state. The separate coordinator then terminated its fixed owned CPU timer and confirmed exit. | A Python sleep fixture, not a model, inference request or existing service |
| [Alive but stale](../evidence/host-guard-alive-but-stale-2026-12-12.jsonl) | Observer was still alive, but a query-start age of 0.425196 s exceeded a synthetic 0.2 s maximum and returned `hold`. | Deliberately shorter than its 2 s sampling interval; not a production freshness contract or natural monitor failure |

Both observers retained one sample/header prefix without a terminal, correctly incomplete. All three owned child exits were confirmed with empty stderr. The first fixture's check-and-CPU-exit interval was 0.003819 s after observer exit; this excludes prior observer startup/termination and is **not** an inference latency, service RTO or SLO. Both guards used a 1,024 MiB demonstration floor; no host pressure was injected and no model-safe budget was inferred. The archived [fixed-fixture harness](../evidence/host-guard-harness-2026-12-12.py) binds source, run identity and owned handles; it is workstation/source-pinned, not a generic model supervisor. Do not run it from the archive in place or use it to signal existing processes.

Twenty-seven CPU/fake-native monitor/guard tests passed on Windows (0.108 s) and Linux (0.080 s); 15 are new guard controls. Full local regression ran **405 tests in 284.277 s**, 404 passed and one isolated-PostgreSQL dependency skip. Tests ran against the exact source/test bytes immediately before the implementation commit; the retained hashes bind those bytes. Project lint passed. Asyncio slow-task messages and a SQLite ResourceWarning were observed without a new leak or host-failure diagnosis. The three original v1 journal summaries still replay exactly; no historical record is retroactively a v2 live observation.

Archived harness lint and 543 documentation links passed. Four evidence/harness hashes, three implementation/test hashes, 51 prior artifact hashes and four frozen inputs were checked. Guard snapshot hashes match complete byte prefixes of the retained native journals; all four recorded signals replay at their captured clocks/liveness inputs, which is historical replay rather than a current liveness check. Historical consistency and the earlier strict startup decision still reproduce block. Publication CI/tested revision are recorded separately in draft PR #19. No GPU startup, inference, service recovery, label approval, configuration/credential change, WSL restart or existing-service signal occurred. Real-model budget/supervisor/abort and WSL-failure-domain acceptance remain pending.

CPU/fake-native tests cover delegation/page conversion, query failure, invalid memory/configuration, configured breach, cancellation, persistence failure, exclusive/outside-checkout storage and prefix/terminal validation. Run:

```bash
python -m unittest discover -s tests -p test_windows_host_monitor.py -v
```

Native Windows observations below are separate from these tests. A deliberately high observation floor exercises the reported breach without allocating memory; it is synthetic policy input. Never create actual host pressure, restart WSL or terminate existing services merely to exercise this observer.

## Native Windows observations — 11 December 2026

The three trials ran **17:14:14–17:14:35 Dubai / 13:14:14–13:14:35 UTC** using native Windows Python 3.14.8 and clean source `166bac7b3744bf4ac0aa1bc4b786ee6852995491`. [Exact trial report](../evidence/windows-host-monitor-trial-2026-12-11.json) · [Source/evidence hashes and verification](../evidence/windows-host-monitor-provenance-2026-12-11.json).

| Trial | Actual result | Scope |
| --- | --- | --- |
| [Normal observation](../evidence/windows-host-monitor-bounded-observation-2026-12-11.jsonl) | 20 samples / 22 complete records; terminal `samples-completed`, exit 0; 19.166310 s including child startup/wait | 1,024 MiB demonstration floor; no workload permission |
| [Synthetic high floor](../evidence/windows-host-monitor-synthetic-high-floor-2026-12-11.jsonl) | First measured sample reported breach; exit 1, 0.102278 s | Artificial 1,048,576 MiB floor above observed total commit limit; no memory pressure injected |
| [Owned observer interruption](../evidence/windows-host-monitor-owned-observer-interruption-2026-12-11.jsonl) | Only the newly owned observer was terminated; three samples / four complete records remained readable; no terminal, correctly `incomplete` | Direct child exit confirmed; no WSL, dashboard, model or existing service was stopped |

The normal trial's minimum measured host-commit headroom was **11,340,800,000 bytes / 10.561943 GiB**. This is a short shared-host observation, not reserved capacity, a workload-attributable footprint or a validated model-startup budget. Durations are observer process intervals, not inference latency, throughput or recovery RTO. All three direct-child exits were confirmed; stderr was empty. Source/test hashes and all journal summaries match the retained bytes.

The [exact harness](../evidence/windows-host-monitor-harness-2026-12-11.py) is workstation-bound to the original layout and source-subject check. Do not run it from the archive in place; any distinct future observation needs fresh paths and an appropriate reviewed source pin. Its timeout/termination logic applies only to newly owned observer children; it creates no descendants or GPU/model processes. The actual interrupted journal had no torn tail; torn-tail handling is covered separately by CPU fixtures.

Twelve targeted CPU/fake-native tests passed on Linux (0.049 s) and Windows (0.043 s). Full local regression ran **390 tests in 210.568 s**, 389 passed and one isolated-PostgreSQL dependency skip. Exact tested source/test bytes were committed as `166bac7`; the suite ran before that local commit. Asyncio slow-task messages and a SQLite ResourceWarning were observed; no memory-leak or host-restart cause is inferred from those diagnostics. Project Python lint passed. Forty-five prior artifacts and four frozen inputs remain unchanged; historical consistency and the earlier strict startup decision still reproduce block. Publication CI/tested revision are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19), separately from these local/native observations.

Archived harness lint and 530 documentation links passed. Five evidence/harness hashes and two source/test hashes bind the recorded revision; all three archived journals replay exactly. Existing dashboard health and operations returned HTTP 200 at point checks. No GPU startup, inference, load or service-recovery acceptance trial occurred. A second WSL restart was not exercised. The missing larger-cache allocation parameters and restart mechanism remain unresolved; continuous VM/process attribution, a validated model host-memory budget, supervisor freshness/ownership handshake and bounded workload abort still need implementation/acceptance before a GPU trial.

Overall release remains blocked. Independent labels/final held-out inference, host-memory budget and model-supervisor integration, unresolved WSL interruption/GPU startup, private staging and enterprise acceptance remain open.
