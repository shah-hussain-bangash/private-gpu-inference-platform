# Safe synthetic-fixture failure diagnostics

## Observed gap

Saved run 51264095554 identified holdout-number-02-en / client_timeout during stream-switchback, but its case report retained no exception subtype, caller elapsed time or delta-presence flag. Those details cannot be reconstructed from the old report. A separate earlier incident had a caller TCP trace; that subtype must not be assigned to this run.

The sampler now accepts an optional synchronous observe_failure callback. Its existing five-value result and outcomes stay unchanged. For caught HTTPX/response-processing exceptions, it provides exactly three fields:

| Field | Meaning |
| --- | --- |
| exception_type | One of the four standard timeout classes, or a safe base class for other caught errors. Custom subclass names and error text are never exported. |
| caller_elapsed_ms | Caller start through exception/context cleanup, rounded to 0.001 ms; null if the clock result is non-finite. This is not server latency or evidence of clock resolution. |
| delta_event_seen | Whether the sampler observed a delta event before failure; it does not retain or establish complete/correct output. |

Error messages, URLs, request/response objects, headers, tokens, prompts, partial text and traceback details are excluded. Completed requests and non-success HTTP statuses keep their existing paths; an HTTP status failure without an exception does not invent an exception record. An absent record does not prove no failure. Optional callback errors are ignored; external cancellation, including CancelledError, propagates. A synchronous callback can stall; this is not a hard observer deadline.

## Explicit fixture opt-in

The evaluator's failure_diagnostics boolean defaults false. The CLI adds --capture-failure-diagnostics, allowed only with declared environment protocol-fixture. This declaration is not independent environment attestation; privacy relies on the field allowlist as well. CPU-model and private endpoint modes cannot enable this option.

Enabled reports declare failure_diagnostics=safe-httpx-failure-v1 and attach request_failure only to cases with a captured exception. Existing case outcomes, language/category denominators, exact scoring, request completion and release thresholds are unchanged. Failed requests still fail the same gate. Failed-request elapsed times are not added to completed-request latency percentiles.

The disposable kind observer explicitly opts in. It emits a fixture_request_failure JSON record to stderr for each captured exception before returning the same gate wrapper. Output contains stage/case/language/outcome plus the three safe fields. It prints no model answer or raw exception. Optional stderr delivery failure does not override the gate. The original allow assertions, timeout values, request count and retry behavior remain unchanged.

## Reproduction and evidence

```sh
python -m unittest discover -s tests -p test_failure_diagnostics.py -v
python -m unittest discover -s tests -v
python -m rehearsal.evaluate --label synthetic --revision <full-sha> \
  --environment protocol-fixture --capture-failure-diagnostics
```

The endpoint must already be an authorized synthetic fixture; the command does not create one. Eight new methods use HTTPX MockTransport, owned cancellable streams and mocked CLI evaluation: timeout subtypes/custom-class privacy, post-delta timeout/closure, callback failure/cancellation, caller cancellation, equivalent scores/blocking, opt-in guards, status/protocol distinctions and CLI forwarding without network calls. Expected full suite: 133 methods (125 main + eight). Actual counts, skips and first-attempt CI results belong in the focused PR. No workstation or GPU test is claimed.

Existing PR checks will run a fresh disposable rehearsal on changed diagnostic code. That is not an unchanged retry or causal repair of either retained failure. A passing rehearsal does not diagnose the earlier failures; emission during a real fixture failure is demonstrated only if that new run actually fails and retains its output. Synthetic injected failures remain labeled synthetic.

No serving gateway/backend, model, prompt, dataset, quantisation/inference setting, quality threshold, release assertion or workflow file changes. No held-out label approval/final inference, paid resource, external deployment, credential mutation or merge. Existing failed runs and pending GPU/NAWA/private-staging/full-service acceptance remain separate.
