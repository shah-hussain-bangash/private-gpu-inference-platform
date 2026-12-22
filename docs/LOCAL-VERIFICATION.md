# Local gateway verification

Five automated tests passed using Python 3.12 and the pinned dependencies. A separate loopback HTTP smoke test started Uvicorn and verified health and an authenticated request containing synthetic Arabic text.

| Design check | Local evidence | Remaining validation |
| --- | --- | --- |
| A1 | Valid bearer token accepted. Invalid identity and invalid request bounds are rejected before dispatch. | Verify organization-issued short-lived identities and upstream call counts at the target ingress. |
| A2 | Overload returns 429 with Retry-After. Timeout has a distinct JSON or stream terminal outcome. Cancelling an in-process streaming request closes the backend iterator and returns active capacity to zero. | Verify disconnect behavior at the hosted proxy and real GPU backend. Measure concurrency, timeout and backpressure at intended load. |
| A3 | Request marker did not appear in captured gateway logs or metrics. The deterministic local backend has no outbound dependency. | Verify egress and identity isolation in hosted staging, and test a separately configured synthetic-only comparison runner. |

The local gateway uses a development-only shared token and per-process capacity counters. Readiness identifies the deterministic test backend. The output cap in the rehearsal counts backend chunks. The [local release rehearsal](LOCAL-RELEASE.md) adds separate operator authorization and tested promotion and rollback. Production identity, release durability, Kubernetes readiness, GPU metrics, cost measurements and workload acceptance remain pending.

[Finite gateway settings](FINITE-GATEWAY-SETTINGS.md) adds four controls for invalid/valid configuration and a synthetic 504/source-close/slot-reuse journey. Local execution remains unavailable; source-observed parent behavior is not a parent runtime measurement. Candidate results must be attributed to the exact Linux CI revision.

[Release refresh regression](RELEASE-REFRESH-COALESCING.md) exercises a controlled overlap in real Chromium against a temporary synthetic demo database, requiring a successful canary POST and an updated summary after the held refresh settles. Parent and candidate evidence must be tied to CI revisions; no local or GPU run is claimed.

[Focused readiness extraction](STRICT-READINESS-CONTRACT.md) reuses six basic and five managed callback regression methods from PR #19. A fresh main-based CPU baseline records false-positive readiness and guard faults; candidate results belong to their exact CI source/merge. Local/GPU execution remains unavailable.

[Focused stalled-delivery extraction](STREAM-DELIVERY-BOUND.md) reuses five methods from PR #19. Fresh main-based CI reproduces two capacity-retention failures under a controlled ASGI send; candidate runs must retain unchanged tests and exact source/merge. The fixtures use no listening socket, model or GPU; local execution remains unavailable.

[Memory ownership controls](MEMORY-REQUEST-OWNERSHIP.md) reproduce four main counter/admission failures and preserve a valid completion/rate control through five synthetic in-process tests. Candidate claims require the unchanged tests and exact CI source/merge; local/GPU execution remains unavailable.

[Bilingual threshold controls](EXACT-BILINGUAL-THRESHOLDS.md) reproduce rounded false acceptance using eleven synthetic arithmetic/MockTransport methods. Candidate verification requires the unchanged tests and exact CI source/merge. No model or fresh held-out run occurs; local/GPU verification remains unavailable.

## Synthetic vLLM finish-state regressions

Six [finish-state regression methods](../tests/test_upstream_finish.py) exercise fragmented upstream fixtures, buffered/streaming failure outcomes, no text exposure from invalid frames, upstream closure and capacity release. See [commands and evidence limits](VLLM-FINISH-STATE.md). Workstation and real-model execution remain pending; obtain actual CI counts from the focused PR.

## Recovery correctness and deadline fixtures

Twelve extracted synthetic methods cover wrong baselines, wrong post-outage answers, later correct answers, retained failed attempts, observer deadlines and external cancellation. Four prior recovery methods remain unchanged. See [reproduction and limits](CORRECT-ANSWER-RECOVERY.md). Source-bound CI results belong in the focused PR; workstation/GPU acceptance remains pending.

## Release JSON intake controls

Eight synthetic [release JSON methods](../tests/test_release_json.py) compare the legacy decoder plus unchanged assessment with strict CLI rejection, and retain valid allow/block controls. See [reproduction and scope](STRICT-RELEASE-JSON.md). Actual CI counts and skips are recorded in the focused PR; workstation/GPU verification remains pending.
