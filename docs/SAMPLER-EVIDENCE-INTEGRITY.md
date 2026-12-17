# Evaluation sampler JSON and frame validation

The shared sampler feeds quality evaluation, load profiles and recovery probes. Its permissive JSON decoder allowed duplicate keys to replace a failure/event type or answer, and accepted nonfinite values in unused metadata. Non-object JSON and malformed standard choices could raise uncaught attribute errors, aborting a run before its failed-case inventory was returned. Empty native deltas could also become completed load samples.

The sampler now uses the existing strict decoder to reject duplicate keys at every depth, nonfinite numbers and overflow. Events must be objects. Standard choices must be a list with at most one choice, an object at integer index zero, and an object delta. Content must be text with valid UTF-8 before its frame is observed. Top-level error takes precedence over a standard answer. Empty deltas do not start timing and cannot alone produce a completed sample.

Malformed samples become `transport_or_protocol_error`, exact match false, and no accepted-output callback. Explicit provider error remains `backend_failure`. Returned failures stay in attempted counts, while only completed responses contribute to completion latency/throughput. This does not convert a failed request into a retry. Exact string scoring, native completion handling and existing supported standard finish reasons (`stop` and `length`) remain unchanged.

## Source-bound synthetic results

[Fixture aggregate](../evidence/sampler-fixture-results-2026-12-16.json): 12 new methods, with positive English/Arabic native and standard responses. Before implementation, 10 methods did not pass: 38 failing assertions and 16 errors across subcases; two positive methods already passed. After the fix, **57 selected tests passed in 1.167 seconds, zero skips**, Windows Python 3.14.8. These counts are software checks, not independent bilingual quality samples.

Integration checks deliberately return malformed JSON for two English requests in a four-request load fixture: all four remain attempted, two complete and two fail, English 0/2 exact and Arabic 2/2. A separate exposed 18-case corpus fixture returns one malformed response followed by 17 author-defined expected answers; all case IDs remain present and status is `incomplete_serving`. This is a failure-accounting fixture, not model quality or a candidate promotion.

One existing dataset test used the Windows default character encoding and failed while reading Arabic. Its temporary input read/write now explicitly uses UTF-8. The initial encoding failure is retained privately, separate from the successful selection. No dataset bytes or labels were changed.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_sampler_evidence test_quality_evaluation test_vllm_backend test_rollout_probe test_recovery test_recovery_correctness test_recovery_deadlines
```

[Provenance](../evidence/sampler-evidence-provenance-2026-12-16.json) binds changed source, strict-decoder dependency, unchanged exposed fixture corpus and protected inputs. It preserves 142 prior artifacts. [Parent CI aggregate](../evidence/recovery-deadline-ci-49730617909.json) belongs to `90721387822e3bbe854ac8b3d9804b4c19532de1`, not this change. Current source, tested merge, CI results and skips are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Lint/type tools are unavailable locally; POSIX process rehearsal is left to CI without starting WSL.

## Acceptance boundary

This validates JSON and the specified frame shapes. It does not independently attest loaded model/runtime, arbitrary provider compatibility, full stream lifecycle/identity, token usage or billing. Prefix text may already have been observed before a later frame fails; such a sample is not completed or scored exact. Existing [gateway stream controls](UPSTREAM-STREAM-CONTRACT.md) remain separate. Historical model output streams were not retained for this parser replay, so old scores cannot be retrospectively recertified under the new parser.

No new model quality, cost, GPU-memory or workstation capacity/recovery measurements were obtained. Historical challenge results, the Arabic abstention regression, network timeouts and startup failures remain unchanged. Frozen policy, prompt identities, dataset/review hashes and held-out pause are preserved; independent review remains 0/30. [Private staging and enterprise acceptance](ACCEPTANCE-HANDOFF.md) remain pending. No existing service, credential, private configuration, original database or shared state was changed; nothing was deployed or merged.
