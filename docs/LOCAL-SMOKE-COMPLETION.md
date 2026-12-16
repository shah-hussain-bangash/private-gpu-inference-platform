# Local smoke completion and revalidation

At parent `1309ffbbd4f48713b79ae964f3c279613df71da8`, the lightweight in-memory controller accepted the first nonempty chunk of each English/Arabic smoke response and then closed the generator. It could approve a backend that subsequently failed, stalled, emitted invalid text or reported invalid usage. A previous approval also remained usable while revalidation was running or after it was cancelled.

Seven regression tests failed against that source (**0.070 s**). The same seven pass after the fix (**0.187 s**). This is a reproduced local release-control defect, not a real-model experiment or a change to frozen quality criteria.

## Resulting behavior

Both existing smoke prompts must now finish successfully, return nonempty text over the complete response and stay within the existing 32,768-byte output bound. Each response is also capped at 1,024 deltas, bounding an immediate empty-delta loop that might otherwise evade a cooperative timeout. Deltas must be UTF-8-encodable strings; stop/length remain the supported finish metadata. Reported usage must satisfy the existing structural accounting validator; missing usage remains unknown. No prompt-token or completion-token count is invented or independently attested.

The existing validation timeout applies to the whole two-prompt operation. Exceptions, oversized/excessive output, invalid metadata and cooperative stalls fail validation and preserve the stable route. Generators are closed on rejection/cancellation. These are in-process bounds for cooperating adapters, not hard process termination or accepted real-worker supervision.

Revalidation changes approval to pending before awaiting the backend. Promotion cannot use an earlier passed check during this interval. Overlapping validation returns 409 `candidate_validation_in_progress` without a second probe. Cancellation releases capacity and leaves approval pending; a subsequent fresh validation can run. Successful/failed completed validation retains existing generation updates. This controller is event-loop-local and in-memory; restart still resets to stable/pending. It adds no persistence, cross-replica release coordination or production authority.

Leading empty/whitespace fragments followed by valid text are accepted only after successful completion of the whole response. This removes chunk-boundary dependence from the documented nonempty-response smoke criterion. It does not change any extraction, citation, abstention or frozen bilingual threshold. A one-token nonempty response cannot establish language quality, correct citations or safe abstention.

The managed release controller and opt-in frozen admission bridge remain separate. Their persisted evidence/model/runtime gates are not replaced by this smoke check. Independent review remains pending (0/30), final held-out inference remains paused and the platform's overall release remains blocked.

## Verification and reproduction

Expanded smoke suite: **12 tests / 0.206 s / no skips**. Related local release/gateway/adapter/inference/evidence selection: **69 tests / 7.478 s**, one optional OpenAI SDK skip, Windows Python 3.14.8. Cases include English late failure, Arabic late failure after English success, post-delta stall, invalid later delta/usage/finish, output overflow, bounded empty-delta repetition with closure, fragmented valid bilingual responses, blocked promotion during revalidation, overlap refusal and cancellation revocation/capacity release.

```powershell
python -m unittest discover -s tests -p test_local_smoke_completion.py -v
$env:PYTHONPATH='tests'
python -m unittest test_local_smoke_completion test_release test_gateway test_vllm_stream_contract test_inference_capabilities test_release_evidence
```

These commands use ASGI clients and synthetic generators; no listener, model or GPU was started. Runtime/image/loaded-model identity, actual model quality, retained network-timeout causes and live recovery/ingress behavior remain unaccepted. No new latency/throughput, GPU memory, cost or service-recovery measurement is claimed.

[Source/test/preservation ledger](../evidence/local-smoke-provenance-2026-12-16.json) · [prior 1309ffb CI aggregate](../evidence/document-failure-ci-49481256015.json). Current publication source/merge identities, CI outcomes and skips are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Lint/type tools are unavailable locally; required checks run in CI.

Existing services, private settings, credentials and databases remain untouched. No WSL/GPU startup, deployment, schema migration or merge occurred. [Private staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
