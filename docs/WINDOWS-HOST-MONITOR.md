# Windows host-memory journal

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

```bash
python -m unittest discover -s tests -p '*host_monitor*.py' -v
```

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
