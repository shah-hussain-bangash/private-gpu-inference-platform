# In-memory request ownership during cleanup

The main WorkloadLimiter accepted request_id but ignored it during admission and completion. This focused downport takes only active-request ownership from the broader #19 work; it does not add token budgets, reconciliation or shared-state features.

## Fresh main reproduction

Test-only source `1860e81622707e77088406610d9fb27c29d9da39`, tested merge `398fcbaba49ad70272c7b6076057c6b1fdc4c643`, adds five current-main API controls against main `a6f175441ddb88dfa6e347464268d6a886499188`.

[CPU baseline CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50999082216) ran 130 tests in 2.629 s: four failures, no errors and three dependency skips. Eight async completions of one of two live requests drove inflight to -6 instead of 1. Wrong-workload cleanup drove an idle peer counter to -1. Concurrent duplicate admission was accepted instead of producing one ValueError. Cleanup of a rejected ID admitted extra work while the original slot was still occupied. The valid completion/arrival-rate control passed.

These are trusted internal limiter API calls with synthetic IDs, not unauthenticated HTTP exploitation or real-model load measurements.

## Narrow change

Track active IDs per memory workload. Refuse a duplicate active admission before adding another slot or arrival-rate entry. Register ownership only after successful admission, and remove/release only an owned ID on completion. Repeated, unknown and rejected-ID cleanup then has no counter effect. Normal completion continues to consume its original arrival-rate allowance.

Tracking retains only active IDs, bounded by successfully admitted work under the configured capacity; completed-ID history is not accumulated or exported. The gateway continues generating fresh UUIDs for logical requests. SharedWorkloadLimiter overrides, database tables, policy limits and release state are unchanged.

The five tests exercise public limiter results and summary counters, including repeated async calls, capacity refusal after invalid cleanup, normal slot reuse and arrival-rate preservation. They do not depend on the new set's internal representation.

## Reproduction and boundaries

In the existing CI dependency environment:

```sh
python -m unittest discover -s tests -p test_memory_request_ownership.py -v
python -m unittest discover -s tests -p test_enterprise_operations.py -v
python -m unittest discover -s tests -v
```

These focused commands are reproduction instructions; none ran locally. Candidate CI must identify source/merge and separate unit, browser, PostgreSQL and Kubernetes outcomes. The test file must remain unchanged from the failing baseline.

Use WorkloadLimiter.admit/complete as the paired API. Direct low-level ActiveWorkload.acquire/release behavior is unchanged and is not made replay-safe; do not mix an untracked low-level acquisition with tracked completion. Request IDs must be fresh per logical admitted request. Completed IDs have no tombstone history: deliberate old-ID reuse, delayed cleanup after reuse, threads, process restarts, replicas and distributed exactly-once behavior are outside this memory-only contract. The change is not authentication or proof of worker abort.

[Broader #19 completion controls](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/1777c664f6f3a793294f0334b1aef238f66d8d84/tests/test_workload_completion.py) additionally cover token-accounting behavior unavailable on this main base. No such token feature or historical result is claimed here.

The five new ownership controls are memory-only: they start no socket, database or worker. Full CI separately exercises its existing disposable HTTP/database/container/Kubernetes fixtures. No local/GPU/model/WSL run, change to existing services/databases/settings/credentials, intended-environment deployment or repository merge occurs. Independent labels remain 0/30; final held-out inference, real-worker recovery, NAWA source/IAM and private staging remain pending. PR #19's separate serving timeout is unresolved.
