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

CPU/fake-native tests cover delegation/page conversion, query failure, invalid memory/configuration, configured breach, cancellation, persistence failure, exclusive/outside-checkout storage and prefix/terminal validation. Run:

```bash
python -m unittest discover -s tests -p test_windows_host_monitor.py -v
```

Native Windows observation and owned-observer interruption evidence must be recorded separately from these tests. A deliberately high observation floor can exercise the reported breach without allocating memory; it must be labelled synthetic policy input. Never create actual host pressure, restart WSL or terminate existing services merely to exercise this observer.

Overall release remains blocked. Independent labels/final held-out inference, host-memory budget and model-supervisor integration, unresolved WSL interruption/GPU startup, private staging and enterprise acceptance remain open.
