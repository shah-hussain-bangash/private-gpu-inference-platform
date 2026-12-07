# Failed revalidation and prior approvals

Current behavior update: [startup revocation](REVALIDATION-START.md) supersedes the earlier in-flight approval/storage-failure limits below. Once its start transaction commits, the earlier approval is already cleared, even if the completion/cancellation write later fails. Historical results below retain their original revision and counts.

A previously approved candidate could retain its approval when a later evaluator call raised an unexpected exception. The HTTP request returned 500 without recording a failed validation. An operator could still use that older unexpired approval at the unchanged generation. Existing quality failures and validation timeouts already recorded failure; unexpected evaluator errors now follow that same durable path.

## Behavior

When evaluation raises an ordinary exception, the gateway emits `passed: false`, `reason: validation_error` and the exception class as `error_type`. It records a validation event, clears approval and advances the release generation in the existing transaction. HTTP 422 indicates the recorded failed attempt. Responses, audit records and the new warning contain no raw exception message or traceback. The active model stays unchanged.

Promotion at the old generation is rejected as stale. Promotion at the current generation is rejected for lack of approval. A new successful validation is required before promotion. No release schema, credentials, thresholds, prompts or frozen quality contract changed. This does not integrate the offline workstation policy into serving enforcement.

## Evidence and reproduction

The new synthetic regression test first failed against tracked source `6b2a6e80f0685f4b2acf627e1364f5fc47785260`: all four injected exception classes (ValueError, RuntimeError, httpx.ProtocolError and TypeError) returned 500 rather than a recorded 422 failure. [Aggregate reproduction](../evidence/validation-error-reproduction.json) retains that negative result.

After the fix, the test checks each error with an initially successful approval, verifies the failed audit event and cleared approval after reopening the temporary SQLite store, rejects promotion at both generations, verifies message redaction, then successfully revalidates/promotes. These are deterministic CPU fixtures, not real model acceptance.

```bash
python -m unittest discover -s tests -p test_validation_failure.py -v
python -m unittest discover -s tests -v
```

The existing enterprise CI PostgreSQL test additionally injects a revalidation failure on one gateway and checks revocation from its peer. Local execution skips that integration test without `PLATFORM_TEST_POSTGRES_DSN`. Only the existing isolated CI database is used; do not supply a private/shared production database to reproduce it. [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) records the tested revision and CI result.

## Scope

Revocation takes effect when the failed validation transaction commits. The earlier approval remains valid while a revalidation is in progress, subject to existing generation, policy, expiry and canary checks. This change does not reserve the candidate across replicas during evaluation or revoke on process kill. The [cancellation follow-up](VALIDATION-CANCELLATION.md) handles cancellation observed during evaluation. A storage failure cannot guarantee a durable revocation; database access controls, availability and retained audit evidence remain operational dependencies. Existing generation fencing prevents a stale attempt from overwriting a newer state change.

Final held-out review/inference and private staging acceptance remain pending. This software fix adds no new GPU, serving latency, recovery timing, cost or production acceptance evidence.

Local full-suite verification: 179 tests ran (178 passed, one isolated-PostgreSQL integration skipped); the existing lint gate passed. The separate CI integration supplies its own disposable PostgreSQL service. No live staging run was performed.


