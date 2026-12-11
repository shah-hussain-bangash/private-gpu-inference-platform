# Retained GPU startup failure — 11 December 2026

The latest real-GPU attempt at clean source **`9cb5699a71d3696694af9143c0794c5740ec8231` failed before readiness**. vLLM reported `GPU driver error 2: out of memory` while extending its KV cache. No exposed-quality, load or restart trial ran. This is an unresolved startup/allocator failure, not a new bilingual quality score or inference-recovery result. The configured memory fraction was not reduced and the attempt was not retried unchanged to obtain a pass.

[Raw failed report](../evidence/workstation-attempt-02-report-2026-12-11.json) · [preflight](../evidence/workstation-attempt-02-preflight-2026-12-11.json) · [harness](../evidence/workstation-attempt-02-harness-2026-12-11.json) · [postflight](../evidence/workstation-attempt-02-postflight-2026-12-11.json) · [analysis/ledger](../evidence/workstation-attempt-02-verification-2026-12-11.json) · [blocked decision](../evidence/workstation-attempt-02-decision-2026-12-11.json) · [hash/source provenance](../evidence/workstation-attempt-02-provenance-2026-12-11.json).

## Setup and observed failure

The cached Qwen2.5-3B-Instruct-AWQ model revision `3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd`, tokenizer/config/weight hashes, prompt rules and settings match the earlier successful run. Settings stayed AWQ/float16, seed 0, temperature 0, top-p 1, 16 output tokens, 1,024 context, one active sequence, eager mode and GPU memory fraction 0.55. Pre/post metadata matched Python 3.12.16, vLLM 0.34.0, torch 2.14.0+cu132, transformers 5.22.2 and RTX 3080/driver 610.88. Version metadata does not attest every installed binary or allocator state.

Five preflight samples saw at least **6,624 MiB free**, above the configured nominal **5,632 MiB**. The immediate pre-start check saw **6,707 MiB free** and no driver-listed compute process. Those observations reserved no capacity and did not prove exclusive use; WDDM/other applications can still consume memory. The model loaded weights and performed internal warmup, then cache allocation failed before the runner observed readiness.

The harness window was 12:24:37–12:25:39 Dubai / 08:24:37–08:25:39 UTC. Its wall-clock duration, **62.0934 seconds**, includes setup/startup/cleanup and is not an inference latency or RTO. The 600-second cooperative budget did not expire. The retained report records `RuntimeError` at `model-startup`, failed execution, measurements not started and finalization completed without reported errors. Harness exit was **2**. A gateway was planned by the runner but was never constructed in this attempt.

| Outcome | This attempt |
| --- | --- |
| Model ready | Failed |
| Quality cohorts / completed quality requests | 0 / 0; no scores |
| Load profiles / latency / throughput | Not run / unavailable / unavailable |
| Controlled inference restarts / recovery time | Not run / unavailable |
| Fresh held-out requests / label approval | 0 / pending |
| New telemetry/profile-boundary paths | Not reached; failure occurred before GPU discovery |

## Why preflight is not sufficient

Sanitised review of the previous successful private startup log and this failed log found the same **rounded** vLLM values:

| Logged field | Previous success | Failed attempt |
| --- | --- | --- |
| CUDA-reported free on startup | 8.78 GiB | 8.78 GiB |
| Available KV-cache memory | 3.42 GiB | 3.42 GiB |
| CUDA-reported free after warmup | 6.71 GiB | 6.71 GiB |
| Planned cache | 1,408 blocks / 3.09 GiB | 1,408 blocks / 3.09 GiB |
| Cache extension completed | Yes | No; driver OOM |

These CUDA log values have a different reporting scope from the NVIDIA preflight snapshots. Equal rounded counters and matching recorded versions do not prove identical available allocation, fragmentation, residency, implementation bytes or co-tenancy. The immediate failing operation was a driver allocation in extensible-cache growth; its ultimate cause remains unresolved. No allocator/library patch, cache override, GPU reset, existing-application termination or warning suppression was performed. The retained private-log hashes permit later comparison without publishing raw paths or device/process identities.

## Offline allocation-path inspection

The subsequent [read-only inspection](../evidence/startup-allocation-inspection-2026-12-11.json) hashes four **currently installed** vLLM Python files without importing vLLM/torch or opening a GPU context. Its log hash matches the retained failed startup log. In the inspected `_VirtualBuffer._map_chunk_at`, the first `driver.create` is at line 119; its `RuntimeError` handler calls `torch.accelerator.empty_cache()` at line 123 and retries `driver.create` at line 124. The retained chained traceback includes both create lines and reports OOM at the latter. This is consistent with failure after the built-in cache-emptying retry, rather than evidence that manually repeating the same startup will repair it.

These runtime bytes were hashed after the failed event; their identity at event time is not independently established. The command reports only marker/frame co-occurrence with the current source layout, not causal correlation. Four OOM markers in repeated/chained tracebacks are **not four independent allocation failures**. Requested physical allocation size/granularity, contemporaneous allocator state and ultimate cause remain unknown. Existing successful-run source bytes were not archived, so these hashes cannot establish binary equality between successful and failed starts.

```bash
python -m rehearsal.startup_diagnosis \
  --log /private/retained-worker-startup.log \
  --runtime-root /existing/runtime/lib/python3.12/site-packages/vllm
```

The command reads at most 8 MiB of log and 2 MiB per fixed source file, parses source without executing it, and emits digests, allowlisted integer frame lines and a recognised/unknown retry layout. It exports no source snippets, input paths, process/device identifiers or raw error messages. Missing, oversized or invalid source input produces a sanitised error and exit 2. Exit 0 means the inspection completed, **not release approval**. Unknown layouts remain unknown. Output goes to stdout; preserve it under a fresh filename outside a serving checkout. No worker is launched or retried and no installed file is modified.

The [six synthetic CPU tests](../tests/test_startup_diagnosis.py) cover source non-execution, private-marker exclusion, changed-layout refusal, marker-only ambiguity, repeated traceback handling, sanitised failures and the log-size bound. They do not reproduce a driver allocation failure. The full regression/CI outcomes and exact diagnostic source/test hashes are recorded in the [inspection provenance](../evidence/startup-allocation-inspection-provenance-2026-12-11.json).

## Cleanup and preserved service

Postflight verified unchanged model files and recorded runtime/hardware metadata. The two known API/engine log PIDs were absent, driver compute inventory was empty, the visible named-semaphore count was zero and the harness retained-telemetry-query count was zero. The query count is not evidence that the new telemetry guard ran: that stage was never reached. These are namespace/time-specific observations, not arbitrary-descendant or OS-identity proof.

The failed startup log had no counted one-semaphore warning or named tracker cleanup-error line. This different startup-failure path does not resolve the three earlier successful-run warnings. Existing dashboard health and operations endpoints returned HTTP 200 before/after; this is a status snapshot, not continuous availability or same-process attestation. No existing service, private setting, credential or shared database was changed.

## Baseline/candidate and release gates

There is **no new baseline-versus-candidate result**. The last successful exposed challenge remains source `7c8e6c9`: baseline EN 8/9, AR 5/9; frozen candidate 9/9 each. Its unsafe Arabic old-holdout abstention regression remains documented. Prior load/restart observations remain dated historical results, not evidence that this current revision became ready. See the [earlier successful report](WORKSTATION-REPEAT-2026-12-11.md).

| Strict compiler gate | This failed report |
| --- | --- |
| Challenge | Pending measurement; not passed |
| Held-out | Pending independent review; not passed |
| Source integrity | Passed recorded unchanged-source check |
| Label-review capture | Failed/pending |
| Baseline-prompt identity | Current rules match archive; required reference is outside raw suite in harness, so capture gate fails |
| Generation observations | Failed; no required runs |
| Baseline artifacts | Failed final-envelope gate; separate pre/post cache-file checks matched |
| Inference settings | Passed frozen settings check |
| Baseline runtime/hardware | Failed final-envelope gate; separate metadata checks matched |
| Runtime/hardware stability | Failed final-envelope gate; no raw final-run captures |
| Execution completed | Failed |

Overall decision is **block**, compiler exit **1**. The raw serving report is preserved byte-for-byte. Separate pre/postflight and harness observations are not backfilled into it to manufacture final acceptance.

## Reproduce and next acceptance dependencies

Offline decision replay performs no inference:

```bash
python -m rehearsal.quality_decision evidence/workstation-attempt-02-report-2026-12-11.json
# Expected exit 1 / block. Invalid evidence returns 2.
python -m rehearsal.workstation_audit
# Expected exit 1 / verified historical bundle with release blocked.
```

The [exact executed harness](../evidence/workstation-attempt-02-harness-2026-12-11.py) is archived with its byte hash. It is workstation-bound: it expects the chat's `work/quality-portfolio` layout, existing model/runtime cache and fresh private attempt paths, plus the recorded preflight JSON. Inspect/adapt those constants together for another layout and record new hashes; do not run the archive in place or overwrite the retained attempt. Its 600-second budget is an `asyncio.timeout` around `run`, with cleanup potentially extending it.

For a separately authorised capacity window, use a clean measured checkout, an existing cached runtime/model and fresh private output/work paths. This direct CLI example uses the runner's phase bounds, not the external harness's overall cooperative budget:

```bash
python -m rehearsal.workstation_serving \
  --vllm-executable /existing/model-runtime/bin/vllm \
  --model-dir /existing/pinned/model-cache \
  --work-dir /private/new-owned-attempt \
  --output /existing/private-reports/new-attempt.json
```

The runner uses exposed datasets only; final held-out review/inference remain pending at the owner's request. Recheck model/runtime identity and current headroom first, preserve failed attempts, and record any changed capacity profile as a separate comparison cycle with a new matched baseline. A quiet/exclusive GPU window or further allocator/platform diagnosis is needed before claiming reliable readiness. Do not lower frozen settings to replace this failure with a pass.

Private staging, intended-deployment policy enforcement, real-model canary/rollback, sustained serving, ingress/database/full-service recovery and enterprise acceptance remain pending. [Exact existing-environment prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance). No matched managed workload or attributable cost evidence exists; no private-cost advantage is claimed.
