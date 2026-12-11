# Interrupted instrumented startup — 11 December 2026

**Result: incomplete startup observation; release remains blocked.** One instrumented model-startup attempt at clean `bf1ec5986b42db7435b753316f4ea83584b7cfd4` was interrupted during a WSL restart. No restart/reset command was issued. The restart's cause is unconfirmed; its timing during model startup is not proof that the model, observer, GPU or driver caused it. Do not repeat this GPU workload unchanged while the workstation interruption remains unexplained.

[Retained interruption/recovery ledger](../evidence/model-allocation-interruption-03-2026-12-11.json) · [Unmodified prestart checkpoint](../evidence/model-allocation-checkpoint-03-2026-12-11.json) · [Earlier, separately retained cache-allocation OOM](WORKSTATION-STARTUP-FAILURE-2026-12-11.md).

## What ran and what was captured

The attempt began **16:23:55 Dubai / 12:23:55 UTC**. Cached model/tokenizer/config hashes matched the earlier failed attempt. Frozen Qwen2.5-3B-Instruct-AWQ revision, AWQ/float16, seed 0, context 1,024, one sequence, eager mode and memory fraction 0.55 were unchanged. Generation criteria/settings were retained, but no inference request was sent. Five preflight samples met nominal headroom and reported no driver-listed compute process; those points reserved no capacity and established no exclusivity.

A private child-only `sitecustomize` observer wrapped `cuMemCreate` symbols obtained through ctypes `CDLL` attribute lookup. It recorded parameters before delegating once and recorded the native return code afterward, without additional GPU queries/calls, changing the installed runtime or exporting handles. This instrumentation adds Python/logging work and can alter timing; it is not an uninstrumented comparison. It misses allocation paths that do not use the intercepted lookup. The source and three external executed script hashes are recorded in the checkpoint.

| Observation | Retained result |
| --- | --- |
| Python processes with hook marker | Four, published as process labels without OS PIDs |
| Observed `cuMemCreate` | One request: 2,097,152 bytes, flags 0; pinned device, zero handles/compression/RDMA/usage |
| Native result | 0, success; no release/map trace was collected |
| Failed larger cache-allocation parameters | **Not captured**; the successful granule is not the historical failed call |
| Trace caps / logged write errors | No cap marker; no write-error or sitecustomize-error marker in retained log; this is not completeness proof |
| Separate torch C++ warning | Allocation of 180,355,072 bytes failed; warning reported 6,602,883,072 free / 10,736,893,952 total bytes |
| Harness finalization | No final report/wait receipt; outer WSL command exited 1 with no reported combined output |
| Readiness / inference / quality / load / recovery acceptance | None demonstrated; zero inference requests, quality cohorts, load profiles or acceptance trials |

The torch warning is a separate allocator observation, not the traced successful `cuMemCreate`, a capacity guarantee or an established restart cause. It must not replace the earlier VMM OOM with a newly inferred root cause. There is no attributable peak GPU footprint or per-call free-memory observation.

The private log ends during startup after model loading/internal work. Its SHA-256 and sanitised warning fields are retained; raw paths/logs are private. Trace monotonic time was about 370,528.699 s, while the first post-interruption kernel uptime observation was 63.34 s. New kernel boot messages at 16:24:36 Dubai and an unclean journal-recovery message were observed. These support an intervening WSL/kernel restart; they do not establish its trigger. These read-only observations came from this chat and are not independently attested. No pre-event boot-ID capture or continuous host log was available.

The checkpoint still says `not-started`: it was written before startup, and the harness did not reach its final writer. Logs/events prove startup began. Preserve those original bytes and use the interruption sidecar; do not backfill cleanup/readiness or treat the stale checkpoint as a complete execution report. Recorded trace PIDs were absent afterward, which is weaker than an owned wait receipt or exhaustive descendant/resource cleanup proof.

## Existing dashboard restoration

The existing port-8000 dashboard was observed unavailable after the interruption. Its CPU demo was manually restarted at **16:26:53 Dubai / 12:26:53 UTC**, using the unchanged original checkout `36d60dd4358ba3f33793c38be28e61fa6c262a49` and existing `interface-demo.sqlite`. A private raw database copy was retained before startup; no database was restored over the original, migrated or replaced, and credentials were unchanged.

The before-restart copy and live database both passed SQLite integrity checks. All four release tables matched in row counts and canonical row hashes: `release_state` 1, `release_canary` 0, `release_events` 0, `revisions` 3. These comparisons establish preservation across this manual demo restart, not recovery of any writes lost before the copy. Database payloads remain private. Health and operations endpoints subsequently returned HTTP 200; these are point checks, not continuous availability or full browser acceptance.

Open [the restored local dashboard](http://127.0.0.1:8000/ops/operations/) on the workstation. The archived [restoration helper](../evidence/model-allocation-trace-03-2026-12-11/restore_existing_dashboard_03.py) documents the actual local action. It is not a generic recovery command: it requires the original layout, existing database, free port and fresh backup path. No other project's service was restarted or reconfigured; other workstation applications were not assessed.

**No RTO was measured.** There was no continuous outage poll or proven outage start. This was a manual same-host CPU demo restart, not automatic gateway failover, database restoration, inference recovery or full-service recovery. The two earlier controlled worker-restart measurements remain historical and separate.

## Controls and reproduction boundaries

Seven CPU fake-library controls passed before startup (0.001 s), covering one delegated call, signature/caching behavior, original success/error/exception identity, logging failures, unknown argument shape, unrelated symbols/libraries and the observation cap. They invoke no native library, model or held-out corpus.

```bash
python evidence/model-allocation-trace-03-2026-12-11/check_hook_portable.py
```

The [hook](../evidence/model-allocation-trace-03-2026-12-11/sitecustomize.py) and [interrupted harness](../evidence/model-allocation-trace-03-2026-12-11/run_allocation_trace_03.py) retain their exact executed bytes. The latter is workstation-bound and must **not** be rerun from the archive. It has a 240 s startup polling budget and 300 s cooperative startup timeout, with owned-runner cleanup intended afterward; an environment/process loss can bypass all Python cleanup and final writes, as observed. Trace observation stops after 256 calls per symbol proxy, and logger/cap/missing-return events must make evidence incomplete. No claim is made that Python finally blocks survive host loss.

An initial archive reproduction under the application Python 3.14 hit seven setup errors because an already-loaded `sitecustomize` module hid this archive's module. The separate portable wrapper above loads the exact archived hook/controls by path and restores the prior module binding. All seven controls then passed in 0.001 s; no hook/harness bytes or native attempt was changed or rerun. The original pre-start CPU controls used model Python 3.12 and had already passed. This reproduction failure is retained in the ledger.

The checkpoint, four process trace streams and four original scripts are byte-preserved, with the later portable wrapper hashed separately. Archived script lint and 501 documentation links passed. Twenty-eight earlier artifacts and four frozen inputs remain unchanged. Historical consistency still verifies/block and the earlier strict failed-startup decision is semantically unchanged/block. No application, repository test or workflow implementation changed; full local regression was not repeated for this evidence/scripts/docs increment. Base `bf1ec59` had three passing workflows with 378 tests in each test job and dependency skips. Publication CI/tested revision are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19); CI does not exercise this GPU startup or validate the host interruption.

Next work is read-only workstation/WSL incident investigation and external durable supervision/checkpoints before considering another GPU startup. Do not use automatic retries, lower memory settings, GPU reset or runtime/driver replacement to obtain a pass. Independent labels/final held-out inference remain pending at the owner's request; private staging, intended-deployment controls and enterprise acceptance remain open. This incomplete attempt cannot promote a model or establish production readiness.
