# Cancellation during evaluation

Current behavior update: [startup revocation](REVALIDATION-START.md) supersedes the earlier in-flight approval/storage-failure limits below. Once its start transaction commits, the earlier approval is already cleared, even if the completion/cancellation write later fails. Historical results below retain their original revision and counts.

The [previous error fix](VALIDATION-ERROR-REVOCATION.md) records ordinary evaluator exceptions as failed validation. An `asyncio.CancelledError` bypasses that handler. This follow-up covers task cancellation observed while awaiting evaluation, without converting cancellation into a successful HTTP response or a passing validation.

## Durable cleanup and generation fencing

When the evaluator is cancelled, the gateway attempts one failed validation write with `reason: validation_cancelled`. The existing transaction clears approval and advances generation while retaining a sanitised audit event. A strong reference and shielded wait keep that write alive if cancellation is requested again. Once it completes, the request still raises cancellation. Cleanup uses the existing store's connection/lock/statement timeouts; it is not a separately measured recovery-time guarantee.

If another replica already changed the release generation, the stale cancellation record is rejected. The newer decision is preserved, rather than clearing its approval. If persistence fails, a warning records only the exception class, and cancellation still propagates. That case cannot claim durable revocation; an older approval may remain until expiry or another successful state change. Task cancellation messages and raw storage exception text are not added to the audit/warning.

The common validation-detail builder keeps success, ordinary error, timeout and cancellation metadata consistent. The release schema and normal success/failure generation counts are unchanged. No database migration, new credentials or background service is introduced.

## Verification

```bash
python -m unittest discover -s tests -p test_validation_cancellation.py -v
python -m unittest discover -s tests -v
```

Four focused tests use deterministic CPU gateways and temporary SQLite state:

| Case | Required observation |
| --- | --- |
| Cancellation with prior approval | Cancelled request remains cancelled; approval cleared; event persists after reopening; stale/current promotion blocked; later successful revalidation permits promotion |
| Repeated cancellation | One record attempt; request waits for that write; exactly one failed event |
| Newer peer approval | Stale cleanup cannot overwrite the peer's generation/approval |
| Injected storage failure | Sanitised warning, cancellation propagated, unchanged state accurately retains the old approval; no false revocation claim |

The existing enterprise test adds cancellation on one gateway with revocation observed from its peer through the disposable verified-TLS PostgreSQL service. Local runs skip that integration without its isolated CI configuration. Do not point the test at private/shared state. [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) records the exact tested revision and job results.

## Remaining boundaries

The earlier approval remains available until a failed-validation write commits, subject to existing policy, expiry, canary and generation checks. This does not reserve in-flight evaluation across replicas. It does not guarantee revocation on process kill, host loss, event-loop shutdown, cancellation outside evaluation, or failure of the state store. A client disconnect does not necessarily cancel an ASGI handler; no network-disconnect or Kubernetes shutdown behavior is claimed by these unit tests.

The final held-out review/inference remains pending. These software and protocol fixtures add no real-model quality, serving/recovery timing, private staging, cost or enterprise acceptance evidence. Original measurements, frozen policy, prompts, labels and review manifest remain unchanged.

Local full-suite verification: 183 tests ran (182 passed, one isolated-PostgreSQL integration skipped), and lint passed. The Python 3.14 run emitted SQLite ResourceWarnings; no sustained resource-leak investigation is claimed by this change. CI results are recorded separately against the committed revision.


