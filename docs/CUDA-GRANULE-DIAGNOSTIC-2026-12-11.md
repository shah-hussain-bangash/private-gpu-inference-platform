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

## Conditional profile follow-up

A distinct bounded control at **16:07:30 Dubai / 12:07:30 UTC** examined the current allocator's conditional profile. [Raw result](../evidence/cuda-profile-granule-2026-12-11.json) · [Exact scripts, controls and preservation ledger](../evidence/cuda-profile-provenance-2026-12-11.json). Repository source context was clean `27d5a9b28fecdce36925d8f5a0a3c160df868e99` plus five separately hashed external scripts/dependencies. No model startup occurred.

The inspected installed `utils/vmm_driver.py`, SHA-256 `55a73d05a4f288f6ead506d5f3cef04c63b3f2aba8b277779667d2ca9ebda1f5`, conditionally sets RDMA from device attribute 110 and FABRIC handles from attribute 128 plus IMEX availability. This probe queries both attributes explicitly and examines the **current no-export branch**, not the failed worker's actual export configuration or historical loaded bytes. It imports no torch/vLLM package and does not execute the installed allocator.

| Observation | Result |
| --- | --- |
| Attribute 110 / 128 | Both query result 0, value 0: RDMA/FABRIC reported unsupported |
| Selected profile | Pinned device; zero handles/compression/RDMA/usage; create flags 0 |
| Profile-specific minimum granularity | 2,097,152 bytes; query result 0 |
| Native create / release | One each at 2 MiB; both result 0 |
| Child / context snapshots | Exit 0, empty stderr; current-thread/primary inactive before and after |
| Supervised subprocess interval | 0.090520 s; 15 s wait deadline did not expire |
| Shared-device free-memory points | 6,767 MiB before/after; total 10,240 MiB, driver 610.88 |
| Existing dashboard after control | Health and operations HTTP 200; point observations only |

The hypothesis that this **current no-export capability selection** needs a different RDMA/FABRIC flag was not supported: it selected the same profile as the earlier control. No RDMA-on hardware allocation was exercised. This is not a paired timing benchmark or causal elimination of the original OOM. Actual failed-worker parameters, loaded-model pressure, growth size and context state remain unmeasured. Avoid another unchanged cold-granule retry as an OOM diagnosis.

Eight CPU fake-driver controls passed before the native attempt (0.001 s): ownership/release success, failed creation, unconfirmed release without retry, unsupported/oversized budget, unexpected contexts, sanitised load failure, capability uncertainty/FABRIC refusal and RDMA-off selection. Fake RDMA-on success verifies script wiring only, not hardware support.

```bash
python evidence/cuda-profile-probe-2026-12-11/check_cuda_profile_probe.py
```

The [worker](../evidence/cuda-profile-probe-2026-12-11/cuda_profile_probe_2026_12_11.py) requests at most one minimum granule capped at 2 MiB. The [supervisor](../evidence/cuda-profile-probe-2026-12-11/run_cuda_profile_probe.py) supplies at least 1,024 MiB free admission, a 15 s subprocess wait deadline, clean pinned source, unchanged allocator-source hash and fresh private output. It is workstation-bound: inspect/adapt for a distinct future attempt, never run the archived supervisor in place or repeatedly for a pass. The worker alone has no deadline/headroom check; OS creation/cleanup have no hard-deadline guarantee.

Attribute failure/non-Boolean values or FABRIC support stop this probe without allocation. The installed runtime can instead treat failed attribute queries as false and has IMEX/FABRIC fallback paths; this restricted control does not reproduce those. It opens no IMEX channel and calls no context-create/retain, reserve/map/access/export, kernel or reset APIs. The nested metadata's eleven calls cover its zero-profile prefix only; the outer seven calls are recorded separately. No handle/address/UUID is published. API release plus child exit is not independent all-resource cleanup; driver-library bytes/vendor internals remain unattested. Free-memory points are not reserved capacity, attributable footprint or peak; elapsed time is not inference latency or RTO.

The result and five executed scripts are byte-preserved. Archived controls passed again (eight tests, 0.001 s); script lint and 486 documentation links passed. Twenty-one earlier artifacts and four frozen inputs remain unchanged; historical consistency and the failed-startup decision still reproduce block. Application, repository tests and workflows are unchanged; the full local suite was not repeated. Base `27d5a9b` had three passing workflows with 378 tests per repository test job and documented dependency skips. Publication CI is recorded separately in draft PR #19 and does not run native GPU allocation. No quality/load/restart/fresh held-out request or label approval occurred. Startup OOM, independent quality, staging and enterprise acceptance remain open.

## Controls and reproduction

Six **CPU fake-driver controls** passed in 0.001 s before the native attempt. They cover one create/release, failed creation without invalid release, failed release without retry/false completion, oversized/unsupported requests with no allocation, unexpected context state and sanitised load errors. They load no real GPU library. The prior query-control helper is included only as a dependency; it is not counted as six additional hardware observations.

```bash
python evidence/cuda-allocation-probe-2026-12-11/check_cuda_allocation_probe.py
```

The archived [allocation probe](../evidence/cuda-allocation-probe-2026-12-11/cuda_allocation_probe_2026_12_11.py) and [bounded supervisor](../evidence/cuda-allocation-probe-2026-12-11/run_cuda_allocation_probe.py) preserve the executed sources. The [query helper](../evidence/cuda-allocation-probe-2026-12-11/cuda_capability_probe_2026_12_11.py) and [CPU helper](../evidence/cuda-allocation-probe-2026-12-11/check_cuda_capability_probe.py) are byte-identical dependencies of the earlier query-only diagnostic.

The probe itself has no internal deadline or free-memory admission check. The supervisor supplies those, requires a clean pinned source and fresh private output, and is workstation-bound to the original chat layout. Inspect/adapt it for any distinct future attempt; do not run it from the archive in place or invoke the allocation worker repeatedly to obtain a pass. The subprocess wait timeout kills/waits for its direct child on expiry, but OS creation/cleanup are not hard-deadline guarantees. A release failure or timeout must remain a failed/unconfirmed diagnostic, not be silently retried or labelled cleaned up.

No application, repository test or workflow implementation changed in this evidence-only increment. The full local suite was not repeated; base `d0f7dff` had 378 tests (377 passed, one PostgreSQL skip) and all three workflows passed. Archived CPU controls, script lint, exact hashes/report preservation and documentation links are checked separately; publication CI/tested revisions are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Repository CI does not execute the native GPU allocation.

The [acceptance handoff](ACCEPTANCE-HANDOFF.md) remains unchanged in outcome: independent held-out review/final inference, reliable GPU startup, intended-deployment enforcement, staging and enterprise acceptance are pending. Overall release stays **block**. No external deployment, cloud resource, existing-process signal, credential change or shared-state migration occurred.
