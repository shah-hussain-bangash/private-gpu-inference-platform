# Strict readiness callbacks and a surviving canary guard

This focused main-based extraction takes the existing readiness handling and eleven regression methods from broad PR #19 at `1777c664f6f3a793294f0334b1aef238f66d8d84`. It makes that change independently reviewable; it does not claim a newly invented capability or reuse historical test timings as current evidence.

## Reproduced main baseline

Test-only source `b802d0db052193538f287c52840014ac1bd2144f`, tested merge `8f7ddc52f9ac205cf681d0654605b7dd9d336c0b`, adds the two test files unchanged to main `a6f175441ddb88dfa6e347464268d6a886499188`.

[CPU baseline CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50993339458) ran 136 tests in 9.301 s: 11 failure entries, two errors and three dependency skips. Failure entries include subtests, so this is not eleven failed test methods. Five truthy malformed results (dictionary, string, integer, float and list) falsely returned readiness HTTP 200. An unexpected candidate callback exception escaped the guard; a truthy dictionary kept a canary active until the owned test guard expired.

The remaining failures concern classified warnings: five falsey malformed values already returned 503, and an active ordinary exception already produced public readiness 503 through the outer handler. The missing managed warning was not a reproduced public HTTP-500 defect. Expected transport/timeouts and caller cancellation controls retain their distinct semantics.

## Extracted behavior

The basic readiness route accepts only boolean True. Other callback values are unready; non-booleans generate a fixed warning without including their payload. False remains quietly unready. The no-callback local demo reports local-test-backend, and liveness remains separate.

The managed helper likewise requires a boolean result. Ordinary unexpected callback exceptions become unready with only their exception class logged, allowing the existing canary guard to use candidate_unready and continue protecting a later rollout. Existing HTTP/timeout handling is retained; cancellation propagates to the owned callback finalizer. SystemExit and KeyboardInterrupt are not swallowed.

The existing canary stop transaction clears canary/approval, retains stable and records its generation/audit event. This patch changes no release threshold, identity, state schema, retry, model setting or storage behavior. The tests exercise one guard stopping a failed candidate and protecting a second rollout, malformed callback values, liveness/readiness, sanitized warnings and timeout/cancellation finalizers.

## Reproduction and limits

In the project's existing CI dependency environment:

```sh
python -m unittest discover -s tests -p test_basic_readiness.py -v
python -m unittest discover -s tests -p test_readiness_guard.py -v
python -m unittest discover -s tests -v
```

The focused commands above are reproduction instructions; no local commands ran. Candidate CI must identify its exact source/merge and distinguish unit results from browser, PostgreSQL and Kubernetes outcomes. The two test files remain unchanged from the failing baseline.

A callback declaration is not proof of loaded model identity, successful generation, capacity, real-worker abort or recovery RTO. Cooperative timeouts require valid finite configuration and cancellable operations; [PR #20](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/20) separately validates startup settings. Ordinary store/monitor faults beyond this helper are not covered. No GPU/model/WSL startup, existing service/database/settings/credentials change, deployment or merge occurs. Independent bilingual review remains 0/30, final held-out inference paused and real-worker/NAWA-source/private-staging acceptance pending.

[Historical broad-branch report](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/1777c664f6f3a793294f0334b1aef238f66d8d84/docs/READINESS-PROBE-FAILURES.md) retains earlier experiments. PR #19's independent continuous-serving failure remains unresolved.
