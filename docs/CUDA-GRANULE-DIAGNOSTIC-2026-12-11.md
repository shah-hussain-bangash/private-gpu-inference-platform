# One-granule CUDA allocation diagnostic — 11 December 2026

One owned subprocess created and released **2,097,152 bytes (2 MiB)** on the existing RTX 3080. Both `cuMemCreate` and `cuMemRelease` returned 0, the process exited 0 with empty stderr, and its current-thread/primary context snapshots remained inactive. This is a successful **small physical-allocation control**, not a model-startup, inference, memory-content, recovery or production-acceptance result. The earlier [worker cache-allocation OOM](WORKSTATION-STARTUP-FAILURE-2026-12-11.md) remains unresolved.

[Raw result](../evidence/cuda-allocation-granule-2026-12-11.json) · [Hashes, controls and preserved evidence](../evidence/cuda-allocation-provenance-2026-12-11.json).

## Setup and observed result

The attempt started at 15:50:22 Dubai / 11:50:22 UTC. The repository was clean before/after at `d0f7dff3729a10c70a7e7d68c37f2fb8277ff90a`; the external probe/supervisor/dependency scripts are bound by their exact hashes, not implied to have existed in that Git revision. There was one native attempt and no automatic retry.

| Field | Observation |
| --- | --- |
| Hardware inventory | RTX 3080, driver 610.88, 10,240 MiB total |
| Diagnostic admission | At least 1,024 MiB free required; 6,861 MiB observed before |
| Allocation profile | Pinned device memory, handle types/compression/RDMA/usage zero; one minimum granule, hard requested-size cap 2 MiB |
| Native create / release | One each; both returned success |
| Sharing, virtual mapping, access or kernels | None |
| Context-create/retain or device-reset APIs | None |
| Context snapshots | Current-thread and primary inactive before and after |
| Owned subprocess | Exit confirmed; 0.117393 s supervised interval; 15 s wait deadline did not expire |
| Follow-up free memory | 6,861 MiB; a point snapshot, not attributable allocation footprint or peak |
| Existing dashboard after attempt | Health and operations endpoints HTTP 200; point observations only |

The interval includes child Python startup, probe/query work and result handling; it excludes surrounding inventory/hash checks. It is not individual API timing, inference latency, throughput or RTO. Free-memory snapshots reserve no capacity, include other applications and cannot prove zero overhead or exclusive ownership.

NVIDIA documents [`cuMemCreate` and `cuMemRelease`](https://docs.nvidia.com/cuda/cuda-driver-api/cuda_driver_api/group__CUDA__VA.html) as allocation-handle creation/release operations. The requested size follows the queried minimum granularity. No mapping or shareable reference was created by this script. A successful release is the observed API result; vendor internals and independent all-resource cleanup are not traced or accepted.

The raw report's `preallocation_metadata` contains the earlier query-only method's eleven calls. The outer result separately records one create, one release and two post-allocation context-state calls. Its nested query-only fields are not cumulative allocation counts. The exact allocated handle/address is never published.

## What this narrows—and what it leaves open

The minimal zero-flag profile can currently create and release one granule. This does not reproduce the failed worker's model weights, warmup, actual allocation size/flags, cache expansion or allocator pressure. It does not validate a larger allocation, mapping/read/write, the CUDA runtime used by torch/vLLM or the original historical state. Shared-library bytes are not independently attested.

No model was loaded and no frozen setting changed, including GPU memory fraction 0.55. The diagnostic's 2 MiB cap and admission threshold are separate bounds for this control, not a smaller candidate-serving configuration or relaxed quality criterion. Original quality/load/restart findings and the failed startup remain intact. Actual failed-worker allocation parameters and contemporaneous state are still needed from a distinct bounded diagnostic attempt.

## Controls and reproduction

Six **CPU fake-driver controls** passed in 0.001 s before the native attempt. They cover one create/release, failed creation without invalid release, failed release without retry/false completion, oversized/unsupported requests with no allocation, unexpected context state and sanitised load errors. They load no real GPU library. The prior query-control helper is included only as a dependency; it is not counted as six additional hardware observations.

```bash
python evidence/cuda-allocation-probe-2026-12-11/check_cuda_allocation_probe.py
```

The archived [allocation probe](../evidence/cuda-allocation-probe-2026-12-11/cuda_allocation_probe_2026_12_11.py) and [bounded supervisor](../evidence/cuda-allocation-probe-2026-12-11/run_cuda_allocation_probe.py) preserve the executed sources. The [query helper](../evidence/cuda-allocation-probe-2026-12-11/cuda_capability_probe_2026_12_11.py) and [CPU helper](../evidence/cuda-allocation-probe-2026-12-11/check_cuda_capability_probe.py) are byte-identical dependencies of the earlier query-only diagnostic.

The probe itself has no internal deadline or free-memory admission check. The supervisor supplies those, requires a clean pinned source and fresh private output, and is workstation-bound to the original chat layout. Inspect/adapt it for any distinct future attempt; do not run it from the archive in place or invoke the allocation worker repeatedly to obtain a pass. The subprocess wait timeout kills/waits for its direct child on expiry, but OS creation/cleanup are not hard-deadline guarantees. A release failure or timeout must remain a failed/unconfirmed diagnostic, not be silently retried or labelled cleaned up.

No application, repository test or workflow implementation changed in this evidence-only increment. The full local suite was not repeated; base `d0f7dff` had 378 tests (377 passed, one PostgreSQL skip) and all three workflows passed. Archived CPU controls, script lint, exact hashes/report preservation and documentation links are checked separately; publication CI/tested revisions are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Repository CI does not execute the native GPU allocation.

The [acceptance handoff](ACCEPTANCE-HANDOFF.md) remains unchanged in outcome: independent held-out review/final inference, reliable GPU startup, intended-deployment enforcement, staging and enterprise acceptance are pending. Overall release stays **block**. No external deployment, cloud resource, existing-process signal, credential change or shared-state migration occurred.
