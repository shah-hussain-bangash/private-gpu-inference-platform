# Retained Kubernetes continuity failure

[CPU run 47818759130](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47818759130) failed on source `3ff580042902d905fcb2a77df326809003516462`, merge checkout `81fdf083722615a74f998e42567b281b90ab0335`. Automated tests, bilingual release replay, loopback recovery, durable releases, burst admission and the container smoke test passed. The Kubernetes isolated-candidate continuity assertion failed: `correct_pairs == sample_pairs > 0`.

| Observation | Result |
| --- | --- |
| Stable caller requests | 81/82 completed; one English `client_timeout` |
| Bilingual probe pairs | 40/41 fully correct; one incomplete, zero incorrect completed pairs |
| Timeout budget | Existing 1 second; unchanged |
| Failed request window | 5.7699–6.7721 seconds on the sampler clock |
| Candidate evaluation phase | 1.1485–11.4753 seconds; failed request lies within it |
| Stable route | Service UID, selector, deployment revision and ready Pod UID unchanged before/during/after |
| Candidate gate | Deliberate Arabic citation failure blocked; stable/rollback checks allowed |

The failure is retained in the [complete caller trace](../evidence/kubernetes-caller-timeout-47818759130.json) and [checksum/provenance and route snapshots](../evidence/kubernetes-caller-timeout-47818759130.provenance.json). Downloaded artifact ZIP SHA-256 matched GitHub before extraction. Byte-preserving attributes protect the retained trace digest. Empty assertion output is not interpreted as a passing summary.

The cause of the timeout is **unresolved**. This sampler has no request ID/upstream timing correlation sufficient to locate the delay. An unchanged route/Pod does not prove uninterrupted successful serving. No production SLO or private staging acceptance follows from this disposable protocol fixture, and no GPU was used.

A repeat uses the same serving/rehearsal code, one-second budget and complete-pair assertion. Only documentation and retained evidence are added after the failed source revision. A later green run is a separate observation; it does not erase this failure or demonstrate a root-cause fix. [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) retains the failed and subsequent run links.

The [offline bilingual error analysis](BILINGUAL-ERROR-ANALYSIS.md) is separate from this serving-fixture observation. Its software and PostgreSQL checks passed on the failed-run source. Final held-out inference and private staging acceptance remain pending. No threshold, timeout, retry policy, credential or running workstation service is changed to obtain a passing check.

## Correlated Kubernetes fixture diagnostics

The [instrumented timeout investigation](KUBERNETES-CORRELATION.md) adds caller IDs, gateway/upstream timing events and filtered capture before owned cluster cleanup. It preserves timeout, retry and continuity criteria and records transport gaps without treating missing evidence as non-receipt. This fixture-only opt-in is separate from production tracing and does not establish that the two earlier timeouts are fixed.
