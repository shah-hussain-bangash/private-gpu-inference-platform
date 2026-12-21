# Bounded streaming response delivery

At parent `c4202846ffb2d468c8c9beb4acd41965863353ba`, a stalled ASGI send could retain the only gateway admission slot indefinitely in local and in-memory workload modes. The generation deadline was checked only while advancing the backend iterator; it could not interrupt a send blocked after a yielded delta. Shared-workload streams already had an outer delivery deadline.

The gateway now applies that existing `timeout_seconds + 5` delivery budget to every streaming response. The budget starts when the response is invoked and covers response headers, body sends and backend iteration. With a valid finite configured timeout and cooperative async operations, expiry cancels delivery, closes the response generator and runs the existing admission cleanup. Buffered responses and the generation deadline are unchanged; no retries, queue or extra serving engine were added.

A timeout after headers cannot reliably deliver a new error frame or status. The ASGI call raises TimeoutError and the connection may end with partial output. Clients must require the appropriate successful terminal frame and treat its absence as incomplete/unknown. Do not automatically replay a private request with an unknown outcome.

## Inference completion is not client delivery

The existing `completed` observation describes backend iteration/validated usage, not proof that the caller received the answer or terminal marker. Inference may complete before a subsequent send stalls. This change releases the slot after the delivery budget; it does not retract bytes, guarantee the client received them, provide remote worker-abort acknowledgement or make inference exactly-once. Failed/unfinished inference retains conservative usage reservations under the existing accounting rules. Completed inference can remain chargeable even when delivery is unconfirmed.

Cleanup remains cooperative: a backend that suppresses cancellation or stalls in native code, or a stuck cleanup/storage operation, is not made preemptible by asyncio. Shared database cleanup still relies on its existing lease when persistence fails. These tests do not establish kernel containment or model/service recovery.

## Reproduced results

Native Windows Python 3.14.8, no listening socket, GPU library, model or WSL startup:

| Check | Result |
| --- | --- |
| Two new integration regressions on parent | 2 tests / 13.096 s / 2 failures / no skips |
| Initial fix, same regressions plus cancellation | 3 tests / 10.139 s / no failures or skips |
| Final related serving/accounting/release selection | 81 tests / 32.480 s / no failures or errors; one optional OpenAI SDK skip |

The integration cases inject an ASGI send that never returns, in both unenrolled local and enrolled memory-workload modes. Each first observes a 429 while the only slot is occupied, then requires expiry within a separate 6.5-second test guard, source closure, zero active capacity, a cancelled inference observation and a successful following request. The configured generation timeout is 0.02 s, making the actual outer delivery budget 5.02 s. Suite durations above are not latency percentiles, load throughput or recovery time.

Three additional controls verify original caller cancellation, legacy ASGI task-group send cancellation, and inference completion followed by an undelivered terminal frame. The two short direct-response deadline controls use 0.03 s budgets. They simulate response delivery and prove neither TCP disconnect behavior nor real worker compatibility.

The baseline was tested before modifying gateway code. The final selection was run against uncommitted changes based on the parent; its exact source hashes are in the [provenance ledger](../evidence/delivery-deadline-provenance-2026-12-21.json). Publication source/merge and remote results are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). [Prior source-bound CI](../evidence/startup-pipe-ci-50755040071.json) remains historical.

## Reproduce without a model

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_delivery_deadline test_gateway test_inference_capabilities test_vllm_stream_contract test_workload_completion test_workload_failure_accounting test_usage_integrity test_managed_release -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Audit exit 1 is expected: verified historical evidence, release blocked.
```

Local Ruff was unavailable (`No module named ruff`); the configured remote lint/type/browser/image and full-suite checks must pass before claiming publication CI success. No lint requirement was removed.

All 236 previously retained artifacts and protected evaluation inputs are byte-preserved. No independent label approval, final inference, new bilingual score, GPU measurement, matched cost result or staging acceptance was obtained. The Arabic abstention regression, startup failures, retained Kubernetes timeouts and default persistent-approval restart gap remain open. Existing services/settings/credentials and unrelated projects are unchanged.
