# Local validation, promotion and rollback

This rehearsal uses two deterministic backend revisions in one gateway process. It verifies routing decisions, separate operator access and continuity of in-flight requests. It uses synthetic English and Arabic requests to require a nonblank first delta and successful completion of each bounded backend invocation. Model quality, Kubernetes rollout and GPU reload time require separate tests.

## Rehearse on loopback

Start the server as described in the [README](../README.md), with `LOCAL_RELEASE_TOKEN` set to a disposable value different from `LOCAL_GATEWAY_TOKEN`. Use the application token for inference and the operator token for the following steps.

| Operation | Expected response from a fresh process |
| --- | --- |
| `GET /internal/releases` | Active `local-stable`, generation 0, candidate check pending |
| `POST /internal/releases/validate` with `X-Release-Generation: 0` | Generation 1, candidate check passed, stable remains active |
| `POST /internal/releases/promote` with generation 1 | Generation 2, candidate active. A new inference returns `X-Model-Revision: local-candidate` |
| `POST /internal/releases/rollback` with generation 2 | Generation 3, stable active. A new inference returns `X-Model-Revision: local-stable` |

Read the current generation before each change. A stale generation receives HTTP 409. A failed candidate check blocks promotion. Rollback clears the approval, so the candidate must be checked again before another promotion. An admitted request keeps its original revision to completion. Release endpoints are disabled when no operator token is configured. Release state resets to stable on process restart.

## Historical initial verification

Nine automated tests passed, including four release-specific tests. They cover separate application and operator credentials, stale generation rejection, blocked promotion after a failed Arabic smoke case, and an in-flight candidate stream completing during rollback while new traffic returned to stable. A separate loopback HTTP run observed stable after validation, candidate after promotion, and stable after rollback.

For hosted operation, persist release state and event records, use organization-issued identity, atomically coordinate multiple serving replicas, pin model artifacts by digest, and measure GPU reload and rollout behavior. A single-GPU rehearsal can exercise sequential switching. A traffic-split canary needs independently verified capacity for both revisions.

## Complete-probe validation

The local probe now consumes both backend invocations to completion under the existing timeout and output cap, with at most 1,024 deltas. A good prefix followed by a failure or truncated upstream stream does not approve promotion. Existing first-delta, identity and generation rules remain unchanged. See [regressions, reproduction and limits](COMPLETE-LOCAL-RELEASE-PROBES.md); the focused PR records current source-bound CI. This remains a serving smoke check rather than model-quality acceptance.

## Revalidation and cancellation

An admitted revalidation clears previous approval before awaiting the candidate. Only one validation may run; an overlapping request receives409/candidate_validation_in_progress. Promotion is blocked until validation passes. Cancellation releases validation ownership and capacity but leaves the check pending at the same generation; read state and validate again. Authentication, stale-generation or capacity rejection does not revoke prior approval. See [revalidation scope and regression checks](LOCAL-REVALIDATION.md).
