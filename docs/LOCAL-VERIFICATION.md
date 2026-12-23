# Local gateway verification

Five automated tests passed using Python 3.12 and the pinned dependencies. A separate loopback HTTP smoke test started Uvicorn and verified health and an authenticated request containing synthetic Arabic text.

| Design check | Local evidence | Remaining validation |
| --- | --- | --- |
| A1 | Valid bearer token accepted. Invalid identity and invalid request bounds are rejected before dispatch. | Verify organization-issued short-lived identities and upstream call counts at the target ingress. |
| A2 | Overload returns 429 with Retry-After. Timeout has a distinct JSON or stream terminal outcome. Cancelling an in-process streaming request closes the backend iterator and returns active capacity to zero. | Verify disconnect behavior at the hosted proxy and real GPU backend. Measure concurrency, timeout and backpressure at intended load. |
| A3 | Request marker did not appear in captured gateway logs or metrics. The deterministic local backend has no outbound dependency. | Verify egress and identity isolation in hosted staging, and test a separately configured synthetic-only comparison runner. |

The local gateway uses a development-only shared token and per-process capacity counters. Readiness identifies the deterministic test backend. The output cap in the rehearsal counts backend chunks. The [local release rehearsal](LOCAL-RELEASE.md) adds separate operator authorization and tested promotion and rollback. Production identity, release durability, Kubernetes readiness, GPU metrics, cost measurements and workload acceptance remain pending.

## Complete-probe release regressions

Eight [probe-completion methods](../tests/test_probe_completion.py) compare legacy prefix acceptance with blocked late failures and verify synthetic vLLM completion, UTF-8/output/delta bounds, timeout/cancellation cleanup, preserved first-delta checks and valid bilingual lifecycle. See [commands and limits](COMPLETE-LOCAL-RELEASE-PROBES.md). Actual CI counts/skips belong in the focused PR; no real-model/GPU acceptance is implied.

## Revalidation regression checks

Run `python -m unittest discover -s tests -p test_release_revalidation.py -v` for six synthetic approval-ownership methods. They cover prior approval during revalidation, concurrent attempts, cancellation/timeout cleanup and retry, failed checks and pre-admission rejection. Actual CI counts and skips are recorded in the focused PR; workstation verification remains pending. See [scope and generation semantics](LOCAL-REVALIDATION.md).
