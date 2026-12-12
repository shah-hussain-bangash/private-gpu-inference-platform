# Retained GPU startup failure — 11 December 2026

The retained real-GPU attempt at clean source **`9cb5699a71d3696694af9143c0794c5740ec8231` failed before readiness**. vLLM reported `GPU driver error 2: out of memory` while extending its KV cache. No exposed-quality, load or restart trial ran. This is an unresolved startup/allocator failure, not a new bilingual quality score or inference-recovery result. The configured memory fraction was not reduced and the attempt was not retried unchanged to obtain a pass.

A later [instrumented startup at `bf1ec59`](WORKSTATION-INTERRUPTION-2026-12-11.md) was interrupted during an unexplained WSL restart. It captured one successful granule, not the failed cache allocation, and cannot replace or resolve this earlier failure. Its incomplete checkpoint and dashboard restoration are recorded separately.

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

## Query-only CUDA capability observation

A separate [real driver query](../evidence/cuda-capability-query-2026-12-11.json) on 11 December at 14:30:03 Dubai / 10:30:03 UTC completed in **0.274551 s**. This includes the owned Python subprocess and driver-query work, not model startup, inference latency or RTO. The repository stayed clean at `8f18c72405efb85dab34ffb9b02db76945a57d97`; the external probe is bound by its exact source hash, not implied to have existed in that Git revision. [Provenance and CPU controls](../evidence/cuda-capability-provenance-2026-12-11.json) retain the exact scripts and four unchanged frozen inputs/14 earlier artifacts.

| Observed field | Result |
| --- | --- |
| Single enumerated CUDA device | Yes |
| Driver API encoded version | 13030; not the vLLM/torch/toolkit package version |
| VMM attribute 102 | Supported |
| Query profile | Pinned device memory; handle types, compression, RDMA and usage flags all zero |
| Minimum / recommended allocation granularity | 2,097,152 / 2,097,152 bytes (2 MiB each) |
| Probe current-thread context before / after | Absent / absent |
| Probe primary context before / after | Inactive / inactive |
| Public driver calls | 11 query/initialization calls; no create/retain, allocation/map, release/reset APIs |
| Subprocess result | Exit 0, empty stderr; 15-second wait deadline did not expire |

A separate follow-up NVIDIA inventory reported RTX 3080, driver 610.88 and 10,240 MiB total. This identifies the current observation's workstation context, not exclusive device ownership or the earlier failed worker's placement. Dashboard health/operations endpoints returned HTTP 200 after the query as point observations.

NVIDIA describes [allocation granularity](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__VA.html) as a property of a specified allocation profile. Query success **does not reserve memory or test `cuMemCreate`**, and cannot show that the earlier failed allocation had a valid size/alignment or enough allocatable capacity. The [attribute identifier](https://docs.nvidia.com/cuda/archive/12.8.2/cuda-driver-api/group__CUDA__TYPES.html) is checked against NVIDIA's published enum. This result establishes basic current support, not its historical state or an OOM repair.

The probe uses only a fixed eight-symbol allowlist. [`cuInit`](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__INITIALIZE.html) initializes the driver API and may preload libraries; [primary-context state queries](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__PRIMARY__CTX.html) are distinct from retaining/resetting a context. The script never calls those mutating APIs or imports torch/vLLM. Vendor initialization internals are not traced; inactive snapshots are local to the fresh probe process and do not describe other processes. Shared-library bytes are not attested, and no device-memory-use measurement is claimed.

The [probe](../evidence/cuda-capability-probe-2026-12-11/cuda_capability_probe_2026_12_11.py) requires Linux/64-bit ABI and refuses multiple enumerated devices or unexpected active context state. [Four CPU fake-driver controls](../evidence/cuda-capability-probe-2026-12-11/check_cuda_capability_probe.py) passed without loading a GPU library; they cover the allowlist, refused inventory/context state, unsupported VMM and sanitised query/load errors. These controls are separate from the one real hardware query.

Run the archived CPU controls without GPU access:

```bash
python evidence/cuda-capability-probe-2026-12-11/check_cuda_capability_probe.py
```

The probe itself has no internal time limit. For another query, use a fresh process supervised with a deadline and retain output under a fresh private filename. This example uses Python's subprocess wait timeout, which kills/waits for its direct child on expiry; process creation/OS cleanup are not hard-deadline guarantees:

```bash
python -c 'import subprocess,sys; raise SystemExit(subprocess.run([sys.executable,"evidence/cuda-capability-probe-2026-12-11/cuda_capability_probe_2026_12_11.py"], timeout=15).returncode)'
```

The [exact executed supervisor](../evidence/cuda-capability-probe-2026-12-11/run_cuda_capability_probe.py) additionally records clean source, hashes and subprocess outcome. It is workstation-bound to the original chat layout and unique output path; inspect/adapt it for a new attempt rather than running it from the archive in place. Exit 0 means a readable capability result, not release approval. Driver/load/refused-state errors return exit 2 with type/phase/code only, without raw exception paths.

No startup retry, GPU reset, existing-process signal, model request, memory-fraction adjustment or installed-runtime change occurred. Actual failed-allocation size/flags and contemporaneous allocator/capacity state remain missing; further diagnosis needs those observations from a distinct bounded attempt. The earlier OOM, semaphore warnings, independent held-out review and private staging/enterprise gates remain unresolved.

A later, separate [one-granule physical-allocation control](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md) successfully created/released 2 MiB with no model or mapping. It does not change this query-only result or the original worker failure, and does not reproduce cache pressure/actual failed-allocation parameters.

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
