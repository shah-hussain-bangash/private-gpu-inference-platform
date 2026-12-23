# Require complete local release probes

## Observed approval gap

At main a6f175441ddb88dfa6e347464268d6a886499188, probe_revision reads one nonblank delta in English and Arabic, closes the source and returns success. A backend can therefore emit a prefix then raise, or an upstream vLLM stream can omit its completion marker, without validation observing that later failure. The operator can subsequently promote the candidate using that prefix-only result.

The local probe now preserves the original first-delta nonblank/type rule and consumes the remaining iterator through normal completion. Later exceptions, invalid chunk types or encoding, excessive output and stalls cannot be hidden behind a good prefix. The existing validation route converts ordinary probe faults/timeouts into failed checks; promotion stays blocked and the stable revision remains active.

## Bounds and compatibility

Probe prompts, model alias, max_tokens=1, credential roles, release-generation checks and configured outer timeout are unchanged. Output uses the existing 32,768-byte UTF-8 cap. A maximum of 1,024 yielded deltas, including empty deltas, bounds observed iterator work. The delta bound and full-consumption approach already exist in draft #19; this focused adaptation preserves main's first-delta requirement and does not import that draft's request usage/finish metadata model.

A normally exhausted vLLM adapter must satisfy its existing supported finish/DONE contract. A valid final length reason still means transport completion, not semantically complete or correct text. Valid completed probes continue through promotion and rollback; rollback clears approval as before. The local release state remains in-process and resets on restart by design. Managed release validation/readiness, durable state and workers are unchanged.

The 1,024-item/byte caps limit accepted observations, not prior allocation size or arbitrary backend CPU/I/O. The existing async timeout and iterator closure remain cooperative. A backend that blocks the event loop or ignores cancellation is not forcibly terminated by this change. Completion/cleanup of the adapter does not attest GPU quiescence or loaded artifacts.

## Reproduction and controls

```sh
python -m unittest discover -s tests -p test_probe_completion.py -v
python -m unittest discover -s tests -v
```

Eight new methods use owned generators, ASGI requests and fragmented synthetic vLLM SSE via HTTPX MockTransport. They cover late English/Arabic faults, missing finish/DONE and late upstream errors, valid completion, UTF-8/type/output/delta bounds, a stall after the prefix, external cancellation/capacity return, bilingual lifecycle and unchanged invalid-prefix rejection.

A renamed copy of the parent prefix-only probe is a legacy-function control, not a full original-revision deployment. The same synthetic late-failure/truncation backends pass that control and are blocked by the changed release endpoint. No external endpoint, real model or GPU is used. Expected full suite: 133 methods (125 main + eight). Actual counts/skips and first-attempt workflow results belong in the focused PR; workstation verification remains pending.

These are two small synthetic serving smoke requests, not English/Arabic model-quality acceptance, independent labels, citation/abstention checks or production approval. No prompts, datasets, frozen quality thresholds, inference settings, workflow files or existing evidence are changed. This does not diagnose or repair either retained Kubernetes timeout. Independent review/final held-out evaluation, GPU, authorized NAWA and private-staging/full-service recovery acceptance remain pending. No merge or deployment.
