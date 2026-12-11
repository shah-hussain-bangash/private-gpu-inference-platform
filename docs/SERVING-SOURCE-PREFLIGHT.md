# Serving source and failure evidence

The workstation serving/load/restart runner now binds Git clean status, revision and both source fingerprints to the checkout containing its code. Previously those commands inherited the launch directory, while the frozen contract and datasets came from the runner checkout. A clean unrelated directory could hide modified serving source, and an unrelated dirty directory could refuse an otherwise clean run or supply the wrong identity.

The dirty-source check also precedes runtime construction, hardware/version queries and model hashing. This keeps the existing clean-source requirement attached to the code being tested. Existing model/settings, workload order, profile sizes, timeouts, restart objectives and release thresholds are unchanged. Development, final and serving runners now all supply an explicit source root to the shared fingerprint helper.

## Post-start GPU discovery

After starting its owned model worker, the serving runner discovers the device through `query_gpu_uuid`. It runs the shared metadata helper in `asyncio.to_thread`, giving the short-lived query a 15-second subprocess timeout without synchronously blocking the event loop. Empty, malformed, MIG-only or multiple-device output is rejected. The identifier must have canonical physical GPU UUID shape; the runner no longer silently selects the first inventory line. Multi-GPU/MIG use needs an explicit placement/evidence design before acceptance.

Previously this stage directly awaited an asynchronous process's `communicate()` with no timeout and selected line zero. A discovery timeout now retains `failure.type=TimeoutExpired` and `failure.step=gpu-inventory`, records failed execution, and enters the existing owned-worker cleanup. It occurs before gateway construction, quality requests, load profiles and recovery trials. Invalid discovery follows the same failure-retention path; no partial measurements are fabricated.

The [read-only workstation observation](../evidence/gpu-inventory-readonly-2026-12-11.json) succeeded with one valid visible physical device. No identifiers were logged and no model was constructed or queried. It records base revision `9b8e7bb47f604c0862aab51fbc5935a47fe5a453` plus the candidate serving-source LF hash; the publication revision and CI checkout are recorded in PR #19. This is a device-discovery smoke check, not a benchmark, GPU allocation/placement attestation or recovery result.

Three [discovery tests](../tests/test_gpu_inventory.py) use synthetic UUIDs and disposable CPU helpers for rejection cases, event-loop progress and timeout propagation. One [serving test](../tests/test_serving_retention.py) injects a post-start inventory timeout and checks retained/redacted failure, exactly one owned-worker stop and no gateway/evaluation/profile calls. It does not kill or hang a real NVIDIA process or model. The ordinary helper test uses a 2-second test timeout; its timeout case uses 0.2 seconds. Production discovery retains 15 seconds.

```bash
python -m unittest discover -s tests -p test_gpu_inventory.py -v
python -m unittest discover -s tests -p test_serving_retention.py -v
```

For a deliberate read-only inventory smoke check on a configured workstation, this prints no UUID:

```python
import asyncio, shutil
from rehearsal.workstation_serving import query_gpu_uuid

async def check():
    await query_gpu_uuid(shutil.which('nvidia-smi') or '/usr/lib/wsl/lib/nvidia-smi')
    print('One valid visible physical device; identifier omitted.')

asyncio.run(check())
```

The timeout applies to helper communication under normal subprocess semantics, not executor queueing, process creation or arbitrary OS stalls. Cancelling the coroutine does not forcibly terminate its executor thread; the helper continues under its own deadline and standard subprocess cleanup. The runner's existing model-stop/failure-retention path still runs. Periodic telemetry's five-second communication wait and potentially unbounded post-kill wait remain separate limits; this change does not establish an end-to-end serving/recovery bound or prove descendant cleanup. A visible UUID is not independent proof of the worker's GPU placement. Existing memory/latency/restart measurements, frozen inputs, pending review and blocked release are unchanged.

## Bounded pre-start metadata

Development hardware capture and serving hardware/runtime-version capture now use the shared [metadata helper](../rehearsal/workstation_metadata.py). Each short-lived query has a **15-second subprocess timeout**, captures stdout, suppresses raw stderr and returns trimmed text. Timeout propagates through the existing failure-retention path as `TimeoutExpired` at `hardware-capture` or `runtime-version`. The initial checkpoint already exists; runtime/model construction is not reached. Reports and CLI summaries retain phase/type only, excluding the exception's command/output/error strings.

Previously these three pre-start paths called `check_output` without a timeout. At source `013da12909758cdd26764df2edc3563110ad45b5`, a new query-shim test recorded three failing subcases for missing deadlines. This is a mocked deadline-policy reproduction, **not an observed hung NVIDIA driver or a measured GPU recovery failure**. The new helper/CPU tests were present as the scaffold before runner integration; the original runner call sites supplied no timeout.

The [tests](../tests/test_workstation_metadata.py) cover normal metadata output, one disposable CPU child timing out, and all three runner failure phases with no model construction. The CPU child prints its PID then sleeps; a test-only 0.5-second timeout triggers Python's standard direct-child termination/wait. Its Linux `/proc` presence check observes the fixture PID absent afterward. This is direct helper evidence, not inference restart, descendant/process-identity proof or a service RTO. Production calls use 15 seconds; no production deadline was reduced to make a test pass.

```bash
python -m unittest discover -s tests -p test_workstation_metadata.py -v
python -m rehearsal.workstation_audit
# Audit expected exit 1: verified retained evidence, release still blocked.
```

This bounds the helper communication under normal OS subprocess semantics; process creation/OS stalls can exceed a nominal timeout. Synchronous capture can occupy the event-loop thread until completion/timeout. Git queries, hashing, worker startup, post-start GPU inventory/monitoring and broader cleanup remain separate paths; this change does not make the entire run time-bounded or fix all metadata hangs. No existing process is enumerated or signalled; the subprocess library manages only its newly created direct helper.

The final runner's existing 15-second runtime/inventory metadata checks are unchanged. No real GPU query, model request, fresh held-out evaluation, benchmark or recovery drill was run for this change. Existing artifacts, frozen policy/prompt/corpus/review and release decisions remain intact; independent held-out review/final inference and private staging remain pending.

To reproduce the missing-deadline assertions, use a disposable checkout at the recorded pre-fix revision and copy the current helper and test file into their matching paths. The two CPU-helper checks pass, while the three runner subcases report absent deadline arguments. Do not replace code in a serving checkout or run a real GPU hang to reproduce this finding.

## Reproduce without serving or a model

```bash
python -W error::RuntimeWarning -m unittest discover -s tests -p test_serving_source.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_serving_retention.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_final_report_retention.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1 / block; no held-out model inference occurs.
```

Three tests create disposable Git repositories and launch from an unrelated checkout. The initial before-fix reproduction produced one failed assertion and two missing-report errors: the wrong checkout supplied the clean/dirty decision. After the fix, clean intended source proceeds past unrelated dirty files to a controlled mocked startup refusal; its saved report has the intended revision and fingerprint. Dirty intended source is rejected even from a clean launch directory, before runtime construction, metadata or output. Actual source mutation during mocked startup is detected by the final fingerprint. The fixtures use distinct revisions to verify attribution explicitly.

Hardware/version responses, model hashing and runtime startup/cleanup are mocked. Every retained fixture report has no quality runs, load profiles or recovery trials. No model, GPU, serving gateway or restart is run; these are software checks, not performance/recovery observations. Original GPU reports are unchanged, and this does not claim an observed attribution error in the archived real-model measurement.

## Limits and operator use

Use absolute model/work/output paths and a fresh owned-runtime work directory. Relative arguments still resolve from the launch directory. The clean-source/fingerprint check does not authenticate Git origin, neutralize Git environment overrides, lock the checkout or detect changes that revert between snapshots. Output must now be outside source, as described below; keep runtime/cache outside source as well.

The original source-only change left atomic retention and raw failure messages open. The subsequent failure-retention change below addresses caught failures and source-tree output; early preflight failures and persistence/host-loss limitations remain. A dirty-source refusal is not a quality failure or a measured service outage.

## Retaining serving failures and partial results

Previously a cleanup error could replace the original startup/evaluation failure and prevent all final evidence from being saved. A mocked startup-plus-cleanup test first reproduced the masking. The runner now retains the primary type/known step as `failure`, records secondary failures by phase in `finalization_failures`, and propagates observed cancellation. Error messages/tracebacks are excluded from reports and CLI failure summaries. This does not redact ordinary synthetic model outputs or arbitrary metadata; it is not a general anonymizer.

After output validation, the frozen contract and initial clean-source/revision/fingerprint checks, a finite atomic `pre-start` checkpoint is saved before hardware/version queries, runtime construction or model hashing. A source recheck must pass before that work. Checkpoints after each completed exposed-quality cohort, load profile and recovery trial have `report_stage=in-progress`. Interrupted work is identified by `active_measurement`; no partial request counts or recovery duration are invented. Captured GPU samples are summarized during finalization if monitoring began; a hard kill can lose samples still held in memory.

`measurement_status` describes the quality/load/restart sequence, while `execution_status` includes cleanup and `finalization_status` describes evidence/cleanup errors. A gateway-cleanup failure after all measurements leaves measurements completed and execution failed. `final-attempt` means the attempt ended, not that quality passed or the service recovered. GPU-monitor, recovery-observer, gateway, runtime and fingerprint failures are retained separately where observed. Completed or failed observers are consumed during cleanup so an observer error cannot replace an earlier baseline timeout; deliberate cancellation of an unfinished owned observer remains expected cleanup. A propagated body error is not counted again as a fabricated gateway-cleanup failure.

The runner uses the shared `rehearsal.report_store` finite JSON, same-directory temporary write, flush/file-sync and atomic replace. Use a unique output name in an existing directory outside source. Source-tree output is rejected before contract/Git queries. Missing parents are not created. A successful initial save replaces any old report with a non-acceptance checkpoint; a later failed save preserves the destination present at that moment. It may be a running checkpoint/latest completed cohort, and if every save fails it may be an older attempt. Check revision, timestamps, stage and command exit status. Save errors retain primary exception causes where possible, with cancellation preserved. CLI failure/cancellation exits are 2/130; a completed attempt with source drift retains exit 1.

Eighteen temporary-file/mocked-pipeline tests cover startup-plus-cleanup masking, metadata/constructor failures, pre-start writability/source checks, refused source output, partial quality/load results, monitoring/observer/gateway cleanup, restart cancellation, separate measurement/execution states, fingerprint failure, incremental/final-save preservation, error precedence and CLI redaction. A final case distinguishes expected observer cancellation from a new cancellation of the caller during cleanup, retaining the original timeout while propagating cancellation. All child processes, GPU readings, model calls, load results and recovery times are mocked or explicitly fabricated. Empty quality case lists and fabricated timings are not real quality/serving/recovery samples. The existing 18 final-report tests exercise the unchanged shared writer. No real model or existing service is touched.

Existing workload counts/order, sampling interval, model settings, restart deadlines/objective and frozen quality thresholds remain unchanged. Added synchronous checkpoint I/O occurs between measurements and can affect scheduling, sampling cadence or thermal/resource state; future comparisons should use the same runner revision and matched settings. Existing per-profile/recovery timers do not include the subsequent checkpoint writes. No new matched performance comparison is claimed, and original GPU evidence is not rewritten.

Early output/contract/Git/fingerprint failures can still precede any report. Atomic replacement is not disk reservation, a power-loss/hard-kill or filesystem-race guarantee; directory metadata is not explicitly synced. Repeated hard interruption and failures/hangs inside cleanup may prevent complete evidence. Failed cleanup is not proof a process/worker stopped. The shared runtime now retains/adopts eventual creation handles after caller cancellation; [non-returning/failed factories and broader ownership limits](OWNED-RUNTIME-LIFECYCLE.md#limits-and-acceptance) remain open. These software checks do not close independent held-out, private staging or enterprise acceptance gates.

Independent held-out review/final inference and private staging remain pending. [Original serving/restart scope](QUALITY-EXPERIMENT-2026-12-07.md#serving-and-recovery) · [Evidence index](EVIDENCE-INDEX.md) · [Owned-runtime lifecycle limits](OWNED-RUNTIME-LIFECYCLE.md) · [Staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).
