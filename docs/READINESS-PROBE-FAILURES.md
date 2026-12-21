# Fail closed on readiness callback faults

The managed gateway's readiness helper previously caught expected HTTP/timeout errors only. An unexpected candidate callback exception escaped into the background canary guard, terminating it; a truthy non-boolean result could keep a canary considered healthy. These failures were reproduced with disposable SQLite/ASGI fixtures at source `29caea9`, not a running GPU service.

## Current behavior

A probe is healthy only if its awaited result is a boolean `True`. Boolean `False`, non-boolean results and ordinary callback exceptions are unready. Expected HTTP/timeout errors retain their existing handling. The helper warns with fixed non-boolean wording or an exception class, excluding the raw exception message and returned payload. Cancellation is not swallowed: `asyncio.CancelledError` propagates, and an owned waiting probe runs its finalizer.

For a matching live canary, the existing guard can now take its `candidate_unready` stop path instead of dying on the callback error. The transaction clears canary/approval and retains stable; the same guard then protects a later rollout. Existing policy/generation checks, observation windows and state-store retry behavior remain unchanged. No schema, lease, credentials, model process or automatic full-service failover is added.

The public `/readyz` endpoint **already returned 503 for ordinary exceptions** through its outer handler. This was not a reproduced HTTP-500 defect. The shared helper now provides consistent classified warnings; truthy non-boolean responses are no longer accepted. `/healthz` remains a liveness check, and a restored boolean-true probe returns readiness 200.

## Local fault controls

The identical five-test draft ran before/after the fix:

| Control | Before | After |
| --- | --- | --- |
| Candidate probe raises unexpectedly; same guard must protect next rollout | Error: exception escapes guard | Canary stops; guard handles next rollout |
| Truthy dictionary returned by candidate probe | Error: canary stays active until test timeout | Unready; canary stops |
| Active exception, safe warning, restored readiness | Assertion failed for helper warning classification; HTTP already 503 | Warning excludes raw detail; 503/liveness 200 and restored readiness 200 verified |
| Caller cancels waiting readiness request | Pass | Pass; cancellation reaches probe finalizer |
| Expected transport/timeout errors | Pass | Pass; existing unready handling retained |

Before: five tests in 13.422 s, one assertion failure/two errors/two passes. After: **5/5 passed in 24.078 s**. Test wall-clock times are not inference latency, recovery timing or performance comparisons. Full local regression ran **445 tests in 210.349 s: 444 passed, one isolated-PostgreSQL skip**; existing project lint passed. Publication CI/full-suite skips and tested merge revision are recorded in draft PR #19.

```bash
python -m unittest discover -s tests -p test_readiness_guard.py -v
python -m unittest discover -s tests -p test_canary_rollout.py -v
python -m unittest discover -s tests -v
ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
```

[Exact source/test hashes, pre-fix classification and preservation ledger](../evidence/readiness-guard-failures-2026-12-12.json) retain 66 prior artifacts/four frozen inputs. Historical per-language and joint-pair analyses replay exactly; the earlier strict startup decision remains blocked. Existing services, databases, private settings and credentials were not changed.

## Acceptance boundary

The fixtures inject callback faults and use synthetic model aliases. They do not measure a real-model failure, GPU crash, service RTO/RPO, request-loss rate or private-staging recovery. Probe handling is not atomic workload admission or in-flight drain; stopping still needs a current matching rollout and successful shared-state write. Other guard/store faults are outside this change. Warning-message tests do not authenticate the backend or guarantee every external logging formatter excludes private context.

Independent labels/final held-out inference remain pending, GPU startup remains unresolved and overall release remains blocked. [Acceptance handoff](ACCEPTANCE-HANDOFF.md) · [Separate persisted-canary startup rule](CANARY-RESTART-CONSISTENCY.md).


## Basic gateway readiness — 21 December 2026

A separate inspection at source `93ea7a20c73f20ae64a2393fb2472304360953be` found that the basic `create_app` readiness route still used Python truthiness directly. The managed helper fixed above already required boolean True; that earlier change did not cover a callback supplied directly to the basic factory. Five truthy malformed values (dictionary, string, integer, float and list) each returned HTTP 200. This was a false-positive readiness defect, unlike the older managed exception-warning control.

The basic route now accepts only `result is True`. Other values return 503; non-booleans produce a fixed warning without the returned payload. Boolean False remains quietly unready. Ordinary callback faults remain sanitized 503 responses, and external cancellation still propagates. No callback retains the explicit `local-test-backend` demonstration status; it does not claim a healthy model.

The identical regression method ran before changing gateway code: **one test / 0.035 s / five failed subtests**, all caused by HTTP 200 instead of 503. Final native Windows Python 3.14.8 selection: **36 tests / 5.366 s / no failures or errors / one optional OpenAI SDK skip**. Six new methods cover five truthy invalid forms, boolean results/liveness, five falsey invalid forms, sanitized ordinary faults followed by a valid callback, timeout versus external-cancellation finalization, and fixture-only status without a callback. Related managed readiness, gateway, adapter and client controls passed. These are software callback/ASGI checks, with no listening socket or model and no recovery timing claim.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_basic_readiness test_gateway test_vllm_backend test_readiness_guard test_inference_capabilities -v
python -m rehearsal.documentation_links
python -m rehearsal.workstation_audit
# Audit exit 1 is the expected verified/blocked historical consistency result.
```

[Source and preservation ledger](../evidence/basic-readiness-provenance-2026-12-21.json) binds the tested code/test hashes; native measurements preceded publication and do not invent a measured commit. All **238 prior artifacts** and protected input maps remain byte-identical. [Parent delivery-fix CI](../evidence/delivery-deadline-ci-50759285317.json) is historical; current source/merge, lint/browser/image/full-suite results and skips are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Local Ruff remains unavailable; remote lint is required.

This closes a software readiness-contract inconsistency. A boolean-true callback is still a declaration, not proof of current loaded artifacts, GPU fit, successful generation, admission, model quality or production availability. No live service, configuration, credential or database was changed. The owner reconfirmed that independent labels remain pending; final inference stays paused. Delegated containment, supervised model startup, independent bilingual acceptance and private staging remain blocked.
