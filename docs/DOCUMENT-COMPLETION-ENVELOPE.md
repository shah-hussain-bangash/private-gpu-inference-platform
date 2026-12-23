# Document completion envelope

## Reproduced application gap

At parent `004795589ff064acaaf2b3529772ddd4d0f72216`, six new regressions failed in **0.801 s**: the document consumer could queue a valid-looking extraction for review despite a length/missing finish signal, non-assistant role, wrong completion object/index, error/refusal metadata or tool-call metadata. Its existing header, stored gateway receipt, strict proposal JSON and citation checks did not cover these envelope fields.

The regression harness generates a real synthetic ASGI gateway response and persists its receipt, then mutates the response envelope before the document consumer reads it. This demonstrates that a matching receipt and correct quoted fact alone are insufficient to validate the surrounding response. It does not establish any real-world tampering, model-quality improvement or cause of the retained network failures.

## Resulting behavior

The consumer requires a `chat.completion` object with the expected model/completion ID, exactly one choice, integer index zero, explicit `stop`, an assistant message and bounded text content. Top-level error metadata and non-null refusal/tool/function metadata are refused. Optional null metadata remains compatible. Existing receipt/header/source/citation and distinct-reviewer checks still apply.

This consumer deliberately refuses `length` even when the text happens to parse as valid proposal JSON. It requires explicit normal completion before a document proposal can enter review. This changes only the synthetic document consumer's acceptance policy; it does not change the general gateway's supported stop/length behavior, model prompts, generation limits, frozen bilingual scoring or release thresholds. Runtime compatibility still requires testing before adoption.

An invalid envelope records a failed application request with sanitized `gateway_body_mismatch`, without storing or echoing its output/proposal. Review cannot accept it. A repeated application request returns the recorded failure without another gateway call. Correct English/Arabic stop completions retain exact citation checks and the simulated distinct-role review path; accepted fixtures still declare `independent_acceptance=false`.

The existing journey digest binds the consumer's source bytes, so this source change invalidates review/use of records bound to prior journey code. It does not silently upgrade or reseal them. LF attributes now preserve this module's source identity across checkouts. No existing journey database was opened, migrated or rewritten; the original service checkout remains unchanged. The public known-task contract and frozen quality inputs are untouched.

## Verification

The same six regressions pass after the fix (**1.721 s**). Expanded verification passed **42 tests / 7.114 s / no skips**, Windows Python 3.14.8. Eight new test methods exercise 15 malformed-envelope variants in both languages (30 synthetic negative cases), optional-null compatibility, refused review, and idempotent retries. Existing document ACL, citation/abstention, stale-contract, cancellation, audit-fault and usage tests remain in the selection.

An intermediate 40-test run passed assertions but failed temporary-directory cleanup because an existing test's SQLite context manager did not close its owned connection on Windows. The test now uses explicit connection closing; the corrected 40-test selection passed in 20.019 s before the expanded selection above. No primary database or running service was touched.

The [positive two-case demonstration](../evidence/document-envelope-positive-2026-12-15.json) records one English and one Arabic synthetic gateway request with correlated persisted receipts, canonical citations and simulated review. It records **two gateway calls, zero real-model requests, live_staging=false, overall_release=block**. These author-defined fixture facts and simulated reviewers are not independent bilingual labels or NAWA pilot acceptance.

[Source/test/preservation ledger](../evidence/document-envelope-provenance-2026-12-15.json) · [prior 0047955 publication CI](../evidence/workload-completion-ci-49476264658.json). Current remote source/merge identities, CI results and skips are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Required lint/type tools are unavailable locally and run in CI.

```powershell
python -m unittest discover -s tests -p test_document_completion_envelope.py -v
$env:PYTHONPATH='tests'
python -m unittest test_document_completion_envelope test_document_journey test_usage_integrity
python -m rehearsal.document_journey_demo
```

The commands use newly owned temporary fixture databases and in-process ASGI clients; they do not start a model or listener. Full task semantics, live external ACL/IAM integration, named human review and representative approved document/model evaluation remain pending in the [NAWA acceptance record](NAWA-PILOT-ACCEPTANCE.md).

Final held-out inference remains paused pending owner label review (0/30) and authorization. No GPU startup, WSL lifecycle action, new serving/recovery measurement, paid provisioning, external deployment or merge occurred. Historical quality failures and network timeouts remain valid and unresolved; [private staging and enterprise acceptance](ACCEPTANCE-HANDOFF.md) remain open.
