# Upstream stream completion contract

The vLLM adapter previously accepted text after a stop/length signal, ignored changed completion IDs or a reported wrong model, and replaced earlier aggregate usage with a later report. Four new regression cases failed against source `09a3c8e6daf241f04d14d1f712c26e828d70d7e2` before the fix. The new per-response state checker rejects those malformed responses instead of presenting them as successful completions.

This is **adapter protocol correctness**, not a new bilingual model score. Frozen prompts, model/generation settings, corpus, quality thresholds and pending review/inference remain unchanged.

## Resulting behavior

Each SSE JSON frame is validated before its content is emitted. The checker accepts zero or one choice per frame, requires integer choice index 0 and a delta object, permits text/role-only fragments, and supports only stop/length finish reasons. After a finish signal no further choice is accepted; a usage-only empty-choice frame and terminal marker remain supported. Valid text accompanying the supported finish signal is preserved.

If model is reported it must equal the operator-configured served model, not the public gateway alias. If completion ID is reported it must be a nonempty string up to 200 characters and stay consistent across reported frames. Optional missing model/ID fields remain compatible with existing fixtures; this cannot establish actual worker/artifact identity. A worker can falsely report consistent values. The independent [worker declaration](WORKER-IDENTITY-CONSISTENCY.md) and [manifest/profile](OFFLINE-WORKER-MANIFEST.md) prerequisites still apply.

Duplicate JSON keys, nonfinite numbers, invalid UTF-8 text, malformed choices and unsupported finish reasons are refused. Usage must contain nonnegative integer prompt/completion/total counts with a consistent sum. At most one non-null aggregate usage record is supported; even identical repeated aggregates are refused. Continuous usage snapshots were not requested by this adapter and are not accepted by this contract. A runtime emitting them, or reporting a different served alias, needs compatibility validation before adoption.

Usage and finish metadata are staged until a supported finish plus [DONE] has been observed. Truncation or any invalid frame leaves request usage unset; missing usage is never guessed. Missing usage remains allowed by the general adapter, while metered/frozen workflows retain their existing separate completeness requirements. There is no new token-count attestation or quality threshold. Existing line/output bounds, request timeouts, retries, grammar, seed/profile and upstream authorization behavior remain unchanged.

Buffered gateway requests return a sanitized 502/backend_failure without an answer if the stream fails. Both legacy and standard SSE can already have delivered earlier valid deltas; they then report backend_failure without a success finish/[DONE]/completed terminal. They do not retract earlier bytes. Consumers must treat those partial responses as failed. Failed streams close their upstream response, release concurrency and record failure; a following valid request can proceed.

## Comparable adapter observations — 14 December 2026

[Pre-fix observations](../evidence/stream-contract-baseline-2026-12-14.json) · [corrected observations](../evidence/stream-contract-candidate-2026-12-14.json) · [source/test/input preservation](../evidence/stream-contract-provenance-2026-12-14.json).

| Identical malformed fixture | Original adapter | Corrected adapter |
| --- | --- | --- |
| Text after supported finish | Completed; offending delta forwarded | Failed; earlier valid delta only |
| Reported model differs | Completed; wrong-model frame forwarded | Failed before text |
| Completion ID changes | Completed; second identity's text forwarded | Failed; earlier first-ID delta only |
| Two conflicting aggregate usage records | Completed; second usage replaced first | Failed; request usage unset |

All four input-byte hashes match across phases. The baseline adapter hash matches the published parent Git blob; the corrected source hashes are retained separately. The original four regressions failed in **0.030 s**, then the focused fix passed four in **0.008 s**. These counts describe deliberately malformed protocol cases, not English/Arabic quality samples or reliability probabilities.

Expanded suite: **18 tests / 1.332 s / no skips**. It covers fragmented Arabic literal preservation with stable envelope/usage, length finish, missing optional metadata, staged usage/truncation, repeated/invalid usage, duplicate/nonfinite/invalid-Unicode JSON, malformed choices/identities, duplicate/missing finish, both downstream stream formats, buffered failure accounting and admission after failure. One newly owned ephemeral loopback HTTP server accepted a synthetic Arabic completion and rejected a deliberately post-finish response; its server/thread were closed/joined. This is actual TCP with synthetic bytes, not a real vLLM worker or language evaluation.

Related adapter/worker/profile/client/tracing/frozen/evidence suites: **91 tests / 74.160 s / no skips**, WSL Python 3.14.4, with required lint/type checks passing. All **110 prior artifacts** and seven protected inputs match parent bytes. The [prior process-approval CI aggregate](../evidence/process-approval-ci-49288695500.json) retains its original 09a3c8e source / 6decb17 merge / run identities; it is not a new execution. Current remote results and exact source/merge revisions are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No real-model inference, fresh held-out evaluation, independent labels, load/latency/throughput/GPU-memory or recovery measurement was performed. Test durations are not RTO. The historical Arabic abstention regression, failed/interrupted GPU startups and Kubernetes TCP failure remain retained and unresolved.

## Reproduce

Use the existing locked application environment, without model startup:

```bash
python -m unittest discover -s tests -p test_vllm_stream_contract.py -v
python -m unittest discover -s tests -p test_vllm_backend.py -v
python -m unittest discover -s tests -p test_worker_identity.py -v
python -m unittest discover -s tests -p test_worker_manifest.py -v
python -m unittest discover -s tests -p test_inference_capabilities.py -v
python -m unittest discover -s tests -p test_frozen_admission.py -v
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

The four original regression methods define the retained malformed inputs and their byte hashes. To investigate the baseline, use an isolated checkout of 09a3c8e with those four regression methods; do not replace files in a running checkout. The synthetic recorded comparison used HTTP mocks with unchanged payloads, and private probe scripts/reports remain outside Git.

The stream checker and strict decoder are now included in release-source binding; applicable fresh validation is required under changed code. This does not authorize the pending held-out run. Real-worker stream compatibility, honest loaded-runtime/profile identity, contained GPU feasibility, independent bilingual review/final-run authorization, actual model/application/recovery and private staging acceptance remain open. Overall release remains blocked; existing services, private settings, credentials and unrelated projects were preserved.
