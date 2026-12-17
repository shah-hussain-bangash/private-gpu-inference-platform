# Document failure correlation

## Reproduced gap

At parent `b1fef8d8ae7e5b33472c1260d7bc70168e3d66e6`, five regressions failed (**0.899 s**): rejected envelopes, malformed JSON, oversized bodies, body timeout and cancellation left failed/cancelled application records without their gateway request ID. The synthetic gateway had already completed inference and persisted a matching receipt. The consumer read the body before validating those headers/receipt and returned correlation only on the normal output path.

This lost the application-to-gateway link needed to distinguish completed gateway work from downstream rejection or transfer failure. It does not explain the historical Kubernetes connection timeouts or establish a problem in a live NAWA deployment.

## Resulting behavior

The consumer validates the existing request/revision/task/language headers and exact persisted completion receipt before reading the bounded response body. Only after both checks pass does it place three fields in a per-submission context: `gateway_request_id`, expected `model_revision`, and `gateway_receipt=completed`.

If body transfer, JSON decoding, completion-envelope validation or subsequent processing fails, those verified fields are retained on the failed application record. Cancellation retains them on the cancelled record and still propagates `CancelledError`. A completed gateway receipt is **not** a successful application result: state, failure category and review eligibility remain separate. Invalid envelopes still fail, partial/raw output is discarded and failed/cancelled records cannot be accepted by review.

Missing or mismatched receipts, invalid headers, and timeout during receipt lookup do not produce trusted correlation. No request ID is invented before response headers, and a syntactically valid header alone is insufficient. Context is local to each submission, so concurrent English/Arabic requests do not share it.

Repeated application requests return the recorded failure without another backend call. Existing transactional finalization remains authoritative: a write failure returns service-unavailable and leaves the request pending/uncertain, blocking automatic resubmission. No receipt is claimed to have persisted when that transaction failed. The existing unique gateway-request constraint remains in force; no schema migration or record resealing occurs.

This changes the consumer's source digest, so records bound to older journey code remain refused by the existing stale-source guard. Existing service/checkouts and databases were not changed. Headers/receipts are consistency checks, not independent loaded-model attestation or proof of response-body integrity.

## Verification

The five regressions passed after the fix (**0.921 s**). The expanded final selection passed **42 tests / 10.988 s / no skips**, Windows Python 3.14.8. Ten new failure-correlation tests cover both languages, rejected body/envelope, bounded body timeout, cancellation and stream closure, missing/mismatched/unvalidated receipt, idempotent retry, refused review, concurrent distinct IDs, timeout before verification and uncertain finalization. Existing successful bilingual citation/review, envelope rejection, permissions, source-digest and audit-fault tests remain in the selection.

The body-stall tests use a one-second test deadline and verify that the intended stage was reached; they do not change the application's default five-second timeout or any frozen quality/release criterion. These are in-process ASGI fixtures backed by newly owned disposable SQLite databases. No real-model call, network serving measurement, independent label review or live workplace-document acceptance is claimed.

```powershell
python -m unittest discover -s tests -p test_document_failure_correlation.py -v
$env:PYTHONPATH='tests'
python -m unittest test_document_failure_correlation test_document_completion_envelope test_document_journey
```

[Source/test/preservation ledger](../evidence/document-failure-provenance-2026-12-15.json) · [prior b1fef8d CI aggregate](../evidence/document-envelope-ci-49478671232.json). Current source/merge identities, CI outcomes and skips are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Required lint/type tools are unavailable locally and run in CI.

The [completion-envelope policy](DOCUMENT-COMPLETION-ENVELOPE.md), frozen inputs, prior failures and source-bound artifacts remain intact. No prompts, labels, generation settings, success thresholds, credentials or existing state were changed. Final held-out inference remains paused pending owner review (0/30) and authorization. GPU startup and [private staging/enterprise acceptance](ACCEPTANCE-HANDOFF.md) remain pending. No merge or deployment occurred.
