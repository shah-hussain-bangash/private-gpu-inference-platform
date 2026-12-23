# Local revalidation owns its approval

At main a6f175441ddb88dfa6e347464268d6a886499188, an admitted revalidation does not clear an earlier passed check before awaiting the candidate. Promotion can therefore use that earlier approval while a newer check is still running. If the newer check is cancelled, the earlier passed value survives. Multiple validations can also enter the candidate concurrently when admission capacity is available.

The local in-process controller now admits only one validation at a time. After authentication, generation, active-revision and capacity checks, it marks the candidate pending before the first await. Overlapping validation returns409/candidate_validation_in_progress without dispatching another probe. Promotion requires a passed check, so it is blocked while validation is pending.

This extracts the validation-owner/pending behavior already present in broad draft #19, without importing its other features. It is independent of #35's complete-probe fix: #35 addresses how the probe completes; this change addresses ownership and approval while the probe is running.

## State and compatibility

Normal completion or timeout retains the existing one-generation increment and passed/failed result. Cancellation propagates, closes a cooperative source and releases capacity/validation ownership in finally. It leaves the check pending and the generation unchanged, so the caller must read state and validate again at that generation; old approval cannot be used. This change does not promise a cancellation audit event or generation increment.

Unauthorized, stale-generation and capacity-rejected requests do not begin a validation and do not revoke existing approval. Ordinary inference may continue in remaining capacity and remains pinned to its selected revision. There is no new queue or lock held across inference. Local state is process memory and resets on restart. This flag is not cross-process coordination; managed/durable controllers are unchanged.

Cleanup and deadlines remain cooperative; arbitrary blocking backends are not forcibly terminated. Request cancellation is tested through an owned ASGI client, not a real proxy disconnect, and does not establish GPU quiescence.

## Verification

```sh
python -m unittest discover -s tests -p test_release_revalidation.py -v
python -m unittest discover -s tests -v
```

Six synthetic regression methods cover pending approval before the first await, promotion blocking while a previous approval exists, duplicate-validation rejection and source-call counts, cancellation followed by successful retry/promote/rollback, timeout cleanup/retry, failed revalidation, and rejected attempts preserving prior approval/capacity. Tests use events to order concurrent operations and watchdogs to avoid hanging. No local execution is claimed; observed CI counts/skips belong in the focused PR. Expected suite:131 methods (125 main plus six).

These are state-transition and serving fixtures, not semantic English/Arabic quality acceptance. No dataset, frozen quality threshold, model setting or workflow changes. Independent held-out labels/final evaluation, workstation/GPU, authorized NAWA, private staging and full-service recovery remain pending. Existing retained Kubernetes timeout failures are not diagnosed or repaired. No merge or deployment.
