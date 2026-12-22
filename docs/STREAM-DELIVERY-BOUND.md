# Bound response delivery in every workload mode

This focused extraction reuses the existing fix and five controls from broad PR #19 at `1777c664f6f3a793294f0334b1aef238f66d8d84`. On main, only shared-database workload streams receive an outer delivery deadline. A generation deadline checked while advancing the backend cannot interrupt an ASGI send stalled after a yielded chunk.

## Current main reproduction

Test-only source `a5717615024c8081b00f8384085422121ab77a97`, tested merge `9367150f2e62e63976c04ddcaf6f3a72d14da9d5`, adds the unchanged test file to main `a6f175441ddb88dfa6e347464268d6a886499188`. [CPU baseline CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50996764656) ran 130 tests in 17.176 s with two failures, no errors and three dependency skips. Both local/in-memory stalled sends remained pending after the 6.5-second guard; the preceding overload check returned 429. The other three delivery controls passed. The fixture cancels/gathers its owned task in finally, including after failure. Later fixture/Kubernetes steps were skipped because unit tests failed.

The two integration cases use an owned in-process ASGI send that waits forever, with unenrolled local and enrolled in-memory workloads. Both first require a 429 while the only slot is occupied. The unchanged tests then require expiry within their separate 6.5-second guard, source closure, zero active/workload capacity and a successful following request. Their configured timeout is 0.02 seconds, so the existing outer delivery allowance is 5.02 seconds. These are test allowances and suite durations, not latency percentiles or recovery RTO.

Three additional controls cover original caller cancellation, legacy ASGI send cancellation and completed inference followed by a stalled terminal frame. A completed backend does not prove that the caller received its terminal response. All fixture tasks are closed in finally; no real socket or worker is started.

## Extracted change

Apply the existing timeout_seconds + 5 delivery budget to every streaming response, and remove the now-unused SharedWorkloadLimiter import. The budget begins when the ASGI response is invoked and covers headers, body sends and backend iteration. Shared-workload allowance, generation deadline, request/release policy and all five tests remain unchanged.

Expiry after headers raises TimeoutError and can leave partial output; clients must require the protocol's successful terminal outcome. Existing inference-completed observations are not redefined as delivery acknowledgements. Unknown outcomes must not be automatically replayed.

## Reproduction and limits

In the project's existing CI dependency environment:

```sh
python -m unittest discover -s tests -p test_delivery_deadline.py -v
python -m unittest discover -s tests -p test_gateway.py -v
python -m unittest discover -s tests -v
```

These focused commands are reproduction instructions, not local run claims. Candidate CI results must name source/merge and separate unit, browser, PostgreSQL and Kubernetes outcomes. The test file's unchanged Git blob is `10f07097c6fe7c29e19fd79b3bcc6eb9e7a1dd91`.

The deadline requires valid finite configuration and cooperative async operations. A callback that suppresses cancellation, blocked native code, stuck cleanup or storage is not made preemptible; existing lease fallback remains. See separate [startup setting validation PR #20](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/20). No remote-worker abort acknowledgement, exactly-once delivery, real-serving capacity or full-service recovery is demonstrated.

[Historical broad-branch evidence](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/1777c664f6f3a793294f0334b1aef238f66d8d84/docs/STREAM-DELIVERY-DEADLINE.md) remains attributed to its original source and workstation. No local/GPU/model/WSL run, existing service/database/settings/credentials change, deployment or merge occurs here. Independent bilingual review is 0/30; final held-out inference and real-worker/NAWA/private-staging acceptance remain pending. PR #19's separate serving timeout remains unresolved.
