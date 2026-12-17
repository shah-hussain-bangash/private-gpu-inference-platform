# Acceptance checkpoint — 17 December 2026

Evaluator/software source: `2d7710f49375ff9969f697fa324e88690434eaf0`. This checkpoint consolidates existing software evidence and runs two read-only audits. It starts no model, consumes no held-out examples, changes no approval and creates no new serving or recovery measurement. Overall release remains **blocked**.

## Software evidence, separate from model acceptance

Tested merge `b7807c1b4ee69783293b85e3e594c6097733bb4d`; [retained CI aggregate](../evidence/gpu-intake-ci-50005141143.json).

| Workflow | Observed result |
| --- | --- |
| [Engineering 50005141143](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50005141143) | 990 tests / 57.861 s / four skips; 79% coverage; lint, configured types, browser, documentation and image-security passed |
| [PostgreSQL 50005141150](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50005141150) | 990 / 59.588 s / four skips; dedicated quota 2 / 0.336 s, rollback 2 / 0.387 s, revocation 2 / 0.322 s; no dedicated skips |
| [CPU 50005141266](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50005141266) | 990 / 59.706 s / seven skips; Kubernetes admission/rollback and independent caller/replacement/promotion audits passed |

Engineering skips require isolated PostgreSQL and three dedicated database fixtures. PostgreSQL generic skips require the optional SDK and three dedicated database fixtures; dedicated database commands passed separately. CPU skips require enterprise signing/encryption, the optional SDK and four database fixture tests. All eleven new dashboard quality-policy tests passed. Browser uploads were intercepted; authored hardware metadata is not real GPU evidence. [Policy intake implementation and commands](DASHBOARD-QUALITY-CRITERIA.md).

## Actual offline checks

```bash
python -m rehearsal.quality_decision evidence/workstation-attempt-02-report-2026-12-11.json
# Observed exit 1: block; two passed, nine non-passing/pending gates.
python -m rehearsal.workstation_audit
# Observed exit 1: verified historical consistency, release block.
python -m rehearsal.documentation_links
# Expected exit 0; external URLs are skipped.
```

Both observed exit-1 outcomes are expected gate decisions, not test-run crashes. The first evaluates the retained failed-startup attempt whose embedded input revision is `9cb5699a71d3696694af9143c0794c5740ec8231`; that field is not today's evaluator source. The second verifies the retained successful measurement bundle at `7c8e6c993227b6029a39aabfe42b0c3336c26254`, replays its decisions with current code and compares its retained pending-review snapshot. These are different inputs and must not be combined into one experiment. [Attempt decision output](../evidence/acceptance-checkpoint-quality-2026-12-17.json) · [Bundle audit output](../evidence/acceptance-checkpoint-audit-2026-12-17.json).

| Gate | Failed-startup input | Historical bundle replay |
| --- | --- | --- |
| Challenge | Pending measurement | Passed on exposed challenge |
| Held-out | Pending independent review | Blocked |
| Source integrity | Passed | Passed |
| Label-review capture | Pending/invalid | Blocked |
| Baseline prompt identity | Incomplete captured reference | Blocked |
| Generation observations | Four required runs missing | Blocked |
| Baseline artifacts | Missing required captured artifacts | Blocked |
| Inference settings | Passed | Passed |
| Baseline runtime/hardware | Incomplete | Blocked |
| Runtime/hardware stability | Incomplete | Blocked |
| Execution completed | Failed/incomplete | Blocked |

A false gate here describes insufficient evidence against the current policy; it does not erase historical measurements or prove the model itself fails that criterion. The audit's `verified` status establishes internal consistency, not independent authenticity, acceptance or current hardware readiness. Protected labels, policy and candidate identity are unchanged; [checkpoint provenance](../evidence/acceptance-checkpoint-provenance-2026-12-17.json) preserves 190 prior artifacts.

## Quality, serving and recovery remain historical

At the December 11 measurement source, baseline → frozen candidate challenge was EN 8/9 → 9/9 and AR 5/9 → 9/9; exposed old-holdout was EN 11/12 → 12/12 and AR 10/12 → 10/12. Arabic citations improved 3/4 → 4/4 while abstentions regressed 2/2 → 1/2. Fresh held-out results remain pending. [Paired analysis and exact setup](BILINGUAL-ERROR-ANALYSIS.md).

Historical load completed 120/120 requests plus 12 warmups. Baseline/candidate completion p95 at concurrency 1/2 was 145.530/302.327 versus 169.612/301.288 ms; throughput 9.025/10.162 versus 7.900/8.457 requests/s. Device-wide sampled peak 8,958 MiB includes other applications. Worker restart observations 27.9569/25.0660 seconds lack baseline-correctness capture; they cannot pass today's recovery rule and do not demonstrate gateway failover, database restoration or full-service recovery. [Settings, measurements and limits](WORKSTATION-REPEAT-2026-12-11.md) · [Recovery rule](RECOVERY-CORRECTNESS.md). No attributable private-cost advantage is established.

## Next acceptance deliverable

Independent bilingual review remains **0/30** against corpus SHA-256 `e3e7b739df6ee42522704f35221ee50c33497078047bdbbc95ccc2858776bbfa`. The existing review packet is prepared; no owner approval is inferred. Final inference stays paused until recorded review, explicit resumption and viable supervised GPU startup prerequisites. Actual real-model promotion/persistence/rollback and intended-environment recovery remain open. No approved private staging is available; required HTTPS/cluster/roles/credentials, verified workers, isolated restore target, monitoring, approved faults and named acceptance owners are listed in the [handoff](ACCEPTANCE-HANDOFF.md) and [staging configuration](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

This documentation milestone changes no runtime code, model, thresholds, label, existing review, credentials, services or shared state. No GPU/WSL startup, provisioning, deployment or merge. Its own CI is recorded separately in draft PR 19 and must not be substituted for the source-bound 990-test results above.
