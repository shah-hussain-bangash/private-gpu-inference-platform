# Workload completion ownership

At parent `a1f895f5de83d4068d9b9f2e759b9f83666ee274`, six new regressions failed (0.143 s): in-memory cleanup could decrement another request's capacity when called twice or with an unknown request ID; duplicate admission could consume another slot; and repeated completion could replace an already settled token charge in memory or shared SQLite. For two twenty-unit reservations under a forty-unit daily budget, settling the first request at twenty and replaying it at zero reduced the recorded charge to twenty, permitting another reservation.

The candidate makes limiter completion idempotent. Memory accounting tracks admitted active request IDs. Only the owning first cleanup removes that ID and releases its slot; duplicate or unknown completion does not release capacity or rewrite usage. Duplicate admission is refused while that ID remains in the accounting history/active set. This is event-loop-local bookkeeping, not a cross-process lock.

Shared SQLite/PostgreSQL completion conditionally closes a nonzero admission lease and reconciles usage only when that transaction closed exactly one row. Closure and reconciliation remain in the existing transaction, serialized by the existing store locking. A replay from another limiter instance or after reconstruction cannot replace the first settled amount. No schema change is needed: the existing zero-expiry marker identifies closed leases.

Missing or invalid usage on the first cleanup retains the reservation. Invalid counters still raise after owned capacity is released; later valid zero reports cannot refund that conservative charge. If an old shared admission has already been pruned, late completion retains its token reservation. This cleanup interface does not support later billing corrections. Database write failure still rolls back the transaction and relies on the existing lease expiry; no successful release is claimed on storage failure.

These are internal cleanup correctness controls. External clients do not receive a new completion API. They do not make request execution exactly-once, retry inference, authenticate a backend's token count or recover a running service. Gateway usage validation and all request limits remain unchanged.

## Verification

The same six regressions pass after the fix (0.224 s). Expanded local verification passed **40 tests / 5.126 s**, with two expected skips: optional OpenAI SDK and dedicated PostgreSQL fixture, Windows Python 3.14.8. Nine completion tests cover memory/shared replay, another active request's capacity, unknown cleanup, duplicate memory admission, missing/invalid usage, valid reconciliation and eight duplicate calls from a peer SQLite limiter.

The new PostgreSQL CI command uses a **new empty disposable database** on the existing runner fixture, requiring an explicit enable flag, exact localhost/port/database, verified TLS and no extra connection options. Its guard refuses other targets before connection. The native scenario checks two limiter instances, eight replayed completions, unknown cleanup, retained token budgets, invalid usage and persisted state after reopening. Generic suites skip that native case; only the dedicated command can establish that evidence. Current source, tested merge, pass/failure and skip counts are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). No local PostgreSQL/WSL service was started.

```powershell
python -m unittest discover -s tests -p test_workload_completion.py -v
$env:PYTHONPATH='tests'
python -m unittest test_workload_completion test_postgres_workload_completion test_usage_integrity test_inference_capabilities test_gateway
```

Dedicated PostgreSQL reproduction is confined to the repository's disposable CI job; do not point its environment variables at shared state. It provisions only a new database inside the job's existing PostgreSQL container, verifies an empty public schema and emits synthetic aggregate results.

[Source/preservation ledger](../evidence/workload-completion-provenance-2026-12-15.json) · [prior a1f895f CI results](../evidence/correlation-json-ci-49473123360.json). Previous malformed-input controls, failed traffic archives and seven frozen evaluation/review inputs are preserved. The historical connection timeouts remain unresolved; green cleanup tests are not a network repair.

No new English/Arabic model score, GPU load/memory measurement, recovery timing or cost comparison was obtained. Final held-out inference remains paused pending owner label review (0/30) and resumption authorization. GPU startup, private staging and enterprise acceptance remain pending. Existing services, credentials and databases were preserved; no merge, shared-state migration or external deployment occurred. [Acceptance handoff](ACCEPTANCE-HANDOFF.md).
