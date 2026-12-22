# vLLM finish-state contract

## Defect and focused scope

At main revision `a6f175441ddb88dfa6e347464268d6a886499188`, the adapter retains only a boolean finish flag but continues processing later choices. A sequence consisting of a text/stop frame, an extra-text frame and `[DONE]` can therefore return the extra text as a completed request. It also accepts boolean/float zero choice indices and can expose text from a frame before noticing a later invalid choice or finish reason.

The larger draft PR #19 already contains stricter state validation in `platform_local/vllm_stream.py` at `1777c664f6f3a793294f0334b1aef238f66d8d84`. This focused change applies the relevant single-choice/finish rules to main's existing adapter. It does not copy draft usage accounting, model identity or other release features, and does not diagnose #19's separate ConnectTimeout.

## Accepted sequence

Each JSON frame has a choices list containing zero or one choice. A nonempty list requires an exact integer index zero and a delta object. Optional content is text. A non-null finish reason must be `stop` or `length`; final text on that same frame remains supported. No subsequent nonempty choice is accepted, including another finish or empty-delta choice. Empty choices metadata frames remain compatible before/after finish.

The whole choice is validated before exposing its text. `[DONE]` succeeds only after the supported finish signal; EOF without `[DONE]` fails. The existing behavior treating `length` as transport completion is preserved: it does not establish semantic completeness or acceptable answer quality.

A protocol failure becomes the existing gateway `backend_failure`: HTTP 502 for buffered responses, or a failure terminal event on an already-started HTTP 200 stream. Text delivered by earlier valid frames cannot be retracted. Regression tests verify upstream closure, capacity returned to zero and absence of a successful outcome for post-finish failures.

## Reproduction and evidence boundary

With the repository's pinned Python dependencies:

```sh
python -m unittest discover -s tests -p test_upstream_finish.py -v
python -m unittest discover -s tests -v
```

Six added methods use fragmented synthetic SSE through HTTPX MockTransport, direct adapter consumption and in-process gateway requests. They cover post-finish content/repeated terminal/empty-delta choices in buffered and streaming modes, frame atomicity, non-integer indices, unsupported reasons, valid Arabic fragments/final text/empty-choice metadata, and required finish/DONE markers. Expected full suite: 131 methods (125 main plus six). Executed counts and skips must be taken from source-bound CI logs; these commands have not been run on the unavailable workstation.

This is deliberately not a complete OpenAI/vLLM protocol validator. Existing SSE line framing and line size, JSON decoding, optional metadata/model identity validation and stopping at the first `[DONE]` remain as before. Trailing bytes after that marker are not inspected. No prompt, model, temperature, grammar, token limit, dataset, quality threshold, request timeout or workload limiter changes.

Real vLLM/GPU interoperability, proxy disconnect behavior, independently reviewed bilingual quality, authorized NAWA integration and private-staging recovery acceptance remain pending. CPU fixtures do not satisfy these gates.
