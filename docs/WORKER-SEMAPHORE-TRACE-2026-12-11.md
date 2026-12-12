# Owned GPU worker semaphore trace — 11 December 2026

One instrumented local Qwen worker reached readiness and stopped under the unchanged owned-process lifecycle. **The warning in this run correlated with a `tqdm` model-loading progress-bar `RLock`, which the tracker then unlinked successfully.** This identifies the creation and cleanup path for this run; why its normal finalization/unregistration was bypassed remains unresolved. It does not reconstruct the three earlier uninstrumented resource identities or establish complete cleanup.

[GPU trace](../evidence/worker-semaphore-trace-2026-12-11.json) · [CPU hook control](../evidence/worker-semaphore-hook-control-2026-12-11.json) · [read-only preflight](../evidence/worker-semaphore-probe-preflight-2026-12-11.json) · [source/data hashes](../evidence/worker-semaphore-provenance-2026-12-11.json).

## Scope and results

Measured clean source: `c14443e64ad71f49fdb36654e74f7fcbd62e4550`. Window: 05:55:01–05:55:48 UTC / 09:55:01–09:55:48 Dubai. Cached model revision `3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd`, vLLM 0.34.0, Python 3.12.16, RTX 3080 10 GiB and frozen startup settings matched the prior manifest/runtime in the preflight. Five samples showed at least 6,804 MiB free against the configured 5,632 MiB fraction. This was observed headroom, not reserved/exclusive capacity.

The temporary child-only `PYTHONPATH` hook observed register/unregister sends and the tracker's existing semaphore cleanup function. Each wrapper called the original operation, preserving its return/exception. It recorded hashed names, process aliases, relative event times and module/function/line stacks. No prompts, arguments, credentials or raw resource names were published. No installed file, warning filter, worker stop implementation or existing service was changed.

| Check | Observed result |
| --- | --- |
| Hook positive control, separate CPU child | One registration → tracker cleanup returned → known name absent; one warning; exit 0 |
| GPU worker readiness / probe errors | Ready / none recorded |
| Hook coverage | Four observed processes including API process; not exhaustive subprocess coverage |
| Executor lock | Registered at `uniproc_executor._init_executor:62`, unregistered through worker initialization at line 68 |
| Progress-bar lock | Registered by `tqdm.std.create_mp_lock:119` during `safetensors_weights_iterator:1214`; no unregister send captured |
| Progress-bar resource identity | Same SHA-256 at registration and both tracker-cleanup events |
| Tracker cleanup | Existing cleanup returned without error; named resource visible before and absent after |
| Shutdown warning / named cleanup-error lines | One semaphore / zero observed |
| Visible named-semaphore counts | 0 before, 1 at ready, 0 after |
| Traced PIDs present afterward | 0; `/proc` presence snapshot only, not general identity/descendant verification |
| Inference requests | 0; readiness uses model discovery only |
| Existing dashboard afterward | Health and operations HTTP 200; snapshot, not continuous availability proof |

The separate executor lock had already been unregistered before weights loaded. The shared-worker-lock construction found in a preliminary multiprocess source scan was not sufficient attribution; this run used the observed uniprocess path. The remaining tracked resource was the `tqdm` lock, with one matching tracker cleanup and one warning. The original three GPU warnings remain retained in their original evidence.

Installed source hashes for `tqdm/std.py`, `uniproc_executor.py` and `weight_utils.py` are in the provenance. The trace gives creation-to-cleanup correlation. It does **not** identify the causal shutdown/finalizer decision that omitted normal unregister, establish all-resource cleanup, or justify hiding warnings/changing signals.

## Reproduce and inspect

The [executed source archive](../evidence/worker-semaphore-probe-2026-12-11/run_worker_semaphore_probe.py), [hook](../evidence/worker-semaphore-probe-2026-12-11/sitecustomize.py), [CPU control](../evidence/worker-semaphore-probe-2026-12-11/check_worker_semaphore_hook.py) and [preflight](../evidence/worker-semaphore-probe-2026-12-11/gpu_rehearsal_preflight.py) are exact measured bytes. They are workstation-bound diagnostic scripts, not a supported portable runner. Do not import the hook into a running service.

For the recorded WSL layout, reconstruct a private workspace containing `work/quality-portfolio` (clean measured revision), `outputs`, `work/gpu_rehearsal_preflight.py`, `work/check_worker_semaphore_hook.py`, `work/run_worker_semaphore_probe.py` and `work/worker-semaphore-probe-2026-12-11-01/hook/sitecustomize.py` from the archive. The cached model and `~/gpuops-vllm/.venv/bin/{python,vllm}` must match the recorded preflight. Run with the existing app/test interpreter from that clean checkout:

```bash
APP_PY=/path/to/app-test-environment/bin/python
CHAT=/path/to/private-diagnostic-workspace
cd "$CHAT/work/quality-portfolio"
"$APP_PY" "$CHAT/work/check_worker_semaphore_hook.py"
"$APP_PY" "$CHAT/work/gpu_rehearsal_preflight.py" \
  --output "$CHAT/outputs/worker-semaphore-probe-preflight-2026-12-11.json"
"$APP_PY" "$CHAT/work/run_worker_semaphore_probe.py"
```

Use fresh private directories. The GPU harness refuses existing output/events/runtime paths; the CPU control refuses an existing event directory. The preflight output itself can overwrite a destination, so supply a fresh path. On another layout/date, adapt constants and hook-control/preflight paths together and record new script hashes; do not reuse the published report as new evidence. The model interpreter is selected explicitly by the CPU script and the vLLM executable's shebang. No network model download is required.

The startup readiness attempt has a cooperative 300-second budget, followed by the existing owned-worker stop/confirmation logic. An indefinitely pending process factory is still an existing cleanup limitation; this is not a guaranteed end-to-end timeout. Instrumentation can perturb timing, so the timestamps here are diagnostic ordering, **not latency, throughput or recovery measurements**. The hook deliberately swallows observation-write failures to preserve original behavior; unobserved paths are possible. No manual shared-memory unlink is performed.

## Validation and acceptance

The CPU positive control and GPU probe exited 0. Artifact/hash checks, offline prior-GPU decision/error replay, frozen-input checks, script syntax/lint and documentation links are publication checks. CI remains separately identified software/fixture evidence.

Quality results are unchanged: exposed challenge baseline EN 8/9, AR 5/9 versus frozen candidate 9/9 each; the unsafe Arabic old-holdout abstention regression persists. The [previous serving/restart measurements](WORKSTATION-REPEAT-2026-12-11.md) remain the latest performance evidence. This probe performs no load test, restart-to-inference measurement, gateway failover, database restore or full-service recovery.

Overall release remains blocked. Independent held-out review/final inference, the final-run evidence envelope, intended-deployment policy enforcement, private staging, real-model canary/rollback and enterprise acceptance remain pending. No cost advantage or production-readiness claim follows from this diagnostic.
