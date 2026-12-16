# Promotion probe timeout and diagnostics

## Retained failure: 15 December 2026

[CPU run 49469133951](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/49469133951), job `152284807097`, passed its existing fixture gates at source `355e3e03659e3030abd975fa02555faab2e6f37e`, merge checkout `d8f8e1542245835eab62f85d9ac3ffeb9df71bf7`. Its concurrent promotion caller nevertheless recorded **271/272 completed requests**, **135/136 correct bilingual pairs**, one incomplete pair and no completed wrong answers. English completed 136/136; Arabic completed 135/136.

The Arabic timeout began 16.1880 s after the stable marker and ended at 17.1908 s (1.0028 s). It occurred after switchback convergence at 12.9129 s, in the restored window (45/46 correct overlapping pairs). No fault injection was scheduled in this promotion-caller window. This is separate from subsequent intentional pod-loss exercises. It is also separate from the retained [December 12 connection timeout](KUBERNETES-CONNECTION-FAILURE-2026-12-12.md); no shared cause is established.

The original promotion probe stored neither correlation IDs nor transport-stage events. `client_timeout` alone cannot identify connect/read/pool timeout or prove gateway nonreceipt. Aggregate pod completion counts match 271 observed completions, which does not establish the timed-out request's path. **Cause remains unresolved.** Later passing runs cannot repair this observation.

Completed-request caller latency, recomputed from rounded elapsed timestamps: nearest-rank p50 **77.7 ms**, p95 **138.0 ms**, max **188.1 ms**, n=271. These approximate statistics exclude the timed-out request and include queueing/network/serving. They are not GPU inference latency or a capacity guarantee. The bounded two-caller, short synthetic workload is not sustained-load acceptance. No GPU memory or attributable cost measurement was made.

The [original caller observations](../evidence/promotion-timeout-49469133951/promotion-caller-observations.json) and [original summary](../evidence/promotion-timeout-49469133951/promotion-caller-summary.json) are retained byte-for-byte from the CI archive. They contain synthetic outcomes and elapsed timings, with no prompts, credentials or workstation diagnostics. The full archive stays local; its GitHub digest and selected-entry hashes are in the [provenance ledger](../evidence/promotion-diagnostics-provenance-2026-12-15.json).

## Implemented change

Future promotion capture uses the existing allowlisted correlation mechanism: a fresh probe ID per request, response request/revision metadata when actually observed, safe HTTP transport-stage events and exception class. Prompts, output, URLs, headers, credential values and exception messages are excluded from diagnostics. It does not invent a gateway request ID when headers were never observed.

The promotion scenario now writes the same bounded request checkpoint used by the isolated scenario. A completed request survives cancellation before the pair/final report completes; unfinished requests and a final completion marker are not fabricated. A write failure or record limit remains visible through existing counters/limit records. Checkpoints use normal file writes, not an fsync/power-loss durability guarantee.

The CI collector copies only the fixed promotion phase/checkpoint filenames, and a snapshot is taken immediately after the promotion sampler ends while both serving pods still exist. The existing final collector also attempts this capture on failure. Capture errors remain visible and do not imply successful correlation. Logs retain existing size/row limits, so joins must check truncation and missing receipts before drawing conclusions.

The one-second request timeout, two caller loops, polling, generation parameters, retry behavior and existing release/continuity gates are unchanged. The existing continuity checks require correct samples in each window; a green workflow does **not** assert every probe completed. Real-model promotion, live ingress failover, database restoration and full service recovery remain unaccepted.

## Local verification and reproduction

Three new tests initially produced two failures and one error against the parent (0.274 s): promotion lacked the correlation header/checkpoint and cancellation used the uninstrumented path. After the fix, all three passed (0.070 s). The final expanded suite passed four tests in 0.071 s. A fourth regression retains the archived timeout and its missing attribution. Related probe, correlation and replacement audits passed **33 tests / 0.681 s / no skips**, Windows Python 3.14.8. An initial test fixture omitted the SSE content type; this was corrected before the recorded baseline.

```powershell
python -m unittest discover -s tests -p test_promotion_diagnostics.py -v
$env:PYTHONPATH='tests'
python -m unittest test_promotion_diagnostics test_rehearsal_correlation test_rollout_probe test_correlation_audit test_replacement_audit
```

The tests include two caller loops with injected ConnectTimeout, distinct correlation IDs, matching checkpoint/final records, no private payload export, unchanged timeout configuration, cancellation retention and the historical incomplete sample. These are synthetic tests, not new model evaluation or proof that the historical timeout is fixed. Current remote source/merge revisions, CI and observed correlation results are tracked in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

Frozen quality inputs and actual review status remain unchanged. Independent review is pending (0/30), final held-out inference remains paused, private staging is unavailable and GPU startup was not attempted. [Acceptance handoff](ACCEPTANCE-HANDOFF.md).

Promotion traffic policy (16 December 2026): [strict observed-request gate and retained 333/334 blocking replay](PROMOTION-TRAFFIC-GATE.md). Every observed request must complete correctly with a matching checkpoint; this is separate from frozen model and live-staging acceptance.
