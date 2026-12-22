# Local gateway verification

Five automated tests passed using Python 3.12 and the pinned dependencies. A separate loopback HTTP smoke test started Uvicorn and verified health and an authenticated request containing synthetic Arabic text.

| Design check | Local evidence | Remaining validation |
| --- | --- | --- |
| A1 | Valid bearer token accepted. Invalid identity and invalid request bounds are rejected before dispatch. | Verify organization-issued short-lived identities and upstream call counts at the target ingress. |
| A2 | Overload returns 429 with Retry-After. Timeout has a distinct JSON or stream terminal outcome. Cancelling an in-process streaming request closes the backend iterator and returns active capacity to zero. | Verify disconnect behavior at the hosted proxy and real GPU backend. Measure concurrency, timeout and backpressure at intended load. |
| A3 | Request marker did not appear in captured gateway logs or metrics. The deterministic local backend has no outbound dependency. | Verify egress and identity isolation in hosted staging, and test a separately configured synthetic-only comparison runner. |

The local gateway uses a development-only shared token and per-process capacity counters. Readiness identifies the deterministic test backend. The output cap in the rehearsal counts backend chunks. The [local release rehearsal](LOCAL-RELEASE.md) adds separate operator authorization and tested promotion and rollback. Production identity, release durability, Kubernetes readiness, GPU metrics, cost measurements and workload acceptance remain pending.

## Synthetic vLLM finish-state regressions

Six [finish-state regression methods](../tests/test_upstream_finish.py) exercise fragmented upstream fixtures, buffered/streaming failure outcomes, no text exposure from invalid frames, upstream closure and capacity release. See [commands and evidence limits](VLLM-FINISH-STATE.md). Workstation and real-model execution remain pending; obtain actual CI counts from the focused PR.
