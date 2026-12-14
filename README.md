# Private GPU Inference & Reliability Platform

[Network counter diagnostics](docs/NETWORK-COUNTER-DIAGNOSTICS.md) add bounded namespace-aware evidence to the disposable rehearsal. The retained connection timeout remains unresolved; counter deltas are not request attribution.

[Offline worker manifests](docs/OFFLINE-WORKER-MANIFEST.md) verify staged artifact bytes and bind catalog/model/runtime declarations to enforced request settings. Synthetic checks pass; actual loaded-worker identity and quality acceptance remain pending.

[Worker declaration checks](docs/WORKER-IDENTITY-CONSISTENCY.md) optionally pin identity on each upstream response, including generation. Synthetic HTTP checks pass; verified live artifacts/runtime/prompt identity remains pending.

Private document inference needs reliable answers as well as a healthy endpoint. I built an authenticated gateway, English–Arabic quality evaluation, durable release controls and an operations console to make both measurable.

**Status: local portfolio demonstration; quality release blocked.** The frozen candidate passes the exposed challenge but retains an unsafe Arabic abstention regression elsewhere. Independent label review/fresh held-out inference remain pending at the owner's request; private staging and enterprise acceptance are unproven.

[Evidence and release gates](docs/EVIDENCE-INDEX.md) · [Acceptance handoff](docs/ACCEPTANCE-HANDOFF.md) · [Local console](http://127.0.0.1:8000/ops/operations/)

[Frozen evidence admission](docs/FROZEN-RELEASE-ADMISSION.md) connects reviewed final evidence to candidate release in an explicit mode. The real pending review blocks admission; no final inference was run.

[Managed approval freshness](docs/RELEASE-EVIDENCE-BINDING.md) blocks stale legacy evaluation evidence and records audited revocation. Frozen final/model release acceptance remains pending.

[Synthetic document journey](docs/SYNTHETIC-DOCUMENT-JOURNEY.md) links document permissions, persisted gateway receipts, exact citation spans and simulated review. Real model and human acceptance remain pending.

[Explicit caller task API](docs/KNOWN-TASK-CONTRACT.md) adds per-workload extraction/cited-answer permissions and safe missing-field clarification. Its prompt quality remains unaccepted; no inferred-routing score is claimed.

[Fixed CPU descendant scenario](docs/CPU-DESCENDANT-SCENARIO.md) checks session changes and parent exit separately from scope cleanup. Native kernel abort acceptance remains pending.

[CPU-only Windows watchdog and WSL helper](docs/EXTERNAL-WATCHDOG-BRIDGE.md) records fresh host observation, private helper lifecycle and a retained refused preflight; real-model supervision remains pending.

[Candidate capability matrix and executable gap register](docs/CANDIDATE-CAPABILITY-MATRIX.md) records branch overlap, exact evidence identities and remaining acceptance work.

[Engineering case study for interviews and technical review](docs/ENGINEERING-CASE-STUDY.md) explains the bilingual regression, serving tradeoff and release decision.

## My contribution

I implemented the gateway and operator workflows, investigated bilingual citation/abstention errors, froze a candidate and acceptance policy, and collected reproducible GPU quality, load and restart evidence. I retained unsuccessful experiments and blocked release when quality or provenance was insufficient. This repository supports review of that work; it does not claim a production deployment.

## Architecture

```mermaid
flowchart LR
  App[Document application] --> Gateway[Authenticated gateway and admission limits]
  Console[Operations console] --> Gateway
  Gateway --> Model[Versioned vLLM worker]
  Model --> GPU[Private GPU]
  Gateway --> State[Release state and audit]
  Eval[Frozen bilingual evaluator] --> Gateway
  Eval --> Decision[Quality evidence and block decision]
```

The local demonstration uses synthetic CPU fixtures and SQLite. The enterprise design uses restricted identities, signed catalogs, private workers and shared PostgreSQL. Frozen workstation policy still needs enforcement and acceptance in the intended deployment. [Detailed architecture](docs/ARCHITECTURE.md).

## Quality results

Historical real-model results from the [11 December repeat](docs/WORKSTATION-REPEAT-2026-12-11.md), measured at `7c8e6c993227b6029a39aabfe42b0c3336c26254`. Baseline: `task-routed`; frozen candidate: `bilingual-fewshot-v1`. Same cached Qwen2.5-3B-Instruct-AWQ weights and workstation settings; only prompt rules differ.

| Dataset | Baseline EN | Candidate EN | Baseline AR | Candidate AR |
| --- | --- | --- | --- | --- |
| Exposed development | 9/9 | 9/9 | 9/9 | 9/9 |
| Old holdout, now exposed regression data | 11/12 | 12/12 | 10/12 | 10/12 |
| Exposed workstation challenge | 8/9 | 9/9 | 5/9 | 9/9 |
| Fresh held-out v2, 30 cases per language | Pending | Pending | Pending | Pending |

All **120 quality requests completed**, reusing 60 case IDs in 30 bilingual pairs across two variants. Outputs [reproduce the original run exactly](docs/WORKSTATION-REPEAT-2026-12-11.md#offline-repeat-comparison--12-december); these are not 120 independent samples. Candidate challenge citations and abstention-category cases each scored 3/3 per language, with no challenge regressions.

The unchanged Arabic old-holdout total hides a regression: citations improve **3/4 → 4/4**, while required abstentions fall **2/2 → 1/2**. One extraction error remains. [Paired errors, case IDs and reproduction commands](docs/BILINGUAL-ERROR-ANALYSIS.md).

These small, exposed synthetic sets use evaluator-supplied task categories and lack independent semantic adjudication. Offline checks reveal answerable-abstention coverage gaps and routing-template shortcuts; neither adds model-quality evidence. [Dataset/routing diagnostics and input validation](docs/BILINGUAL-ERROR-ANALYSIS.md#coverage-and-limits).

The frozen final gate requires challenge **≥8/9 per language**, every citation/abstention-category case correct and no challenge regressions; fresh held-out **≥27/30 per language**, including all 10 citations and 10 abstention-category cases. Every baseline/candidate request must complete. [Exact policy and planned inventory](docs/ACCEPTANCE-HANDOFF.md#next-local-acceptance-steps).

## Serving and recovery

These are historical short-workload measurements on the same shared RTX 3080. The later startup failures produced no new quality, load or recovery results.

| Measured scope | Baseline | Frozen candidate | Limit |
| --- | --- | --- | --- |
| Completion p95, concurrency 1 / 2 | 145.530 / 302.327 ms | 169.612 / 301.288 ms | Fixed-order run; no statistical speedup or production SLO claim |
| Throughput, concurrency 1 / 2 | 9.025 / 10.162 requests/s | 7.900 / 8.457 requests/s | Four profiles: 120/120 measured requests, plus 12 warmups |

Two owned worker restarts recovered exact inference after **27.9569 / 25.0660 s** from observed unready, with the temporary gateway live. These are worker restarts, not gateway failover, database or full-service recovery. Peak sampled device memory during load was **8,958 MiB**, including other applications. Three semaphore warnings remain; the actual vLLM cleanup cause is unresolved. [Latency percentiles, workload, telemetry and recovery limits](docs/WORKSTATION-REPEAT-2026-12-11.md#serving-observations).

## Run the local CPU demonstration

Use Python 3.11+ on Linux or WSL; no GPU is required. If port 8000 is occupied, choose an unused port and preserve the existing service.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock.txt
python -m uvicorn rehearsal.operations_demo:create_app --factory --host 127.0.0.1 --port 8000
```

Open [Operations Console](http://127.0.0.1:8000/ops/operations/), select **Use demo credentials**, then **Sign in**. The [guided walkthrough](http://127.0.0.1:8000/portfolio/) demonstrates blocked validation, eligible-fixture promotion, persistence and rollback. Local links require the server on the same machine and must use its selected port.

![Synthetic operations console; sanitised historical screenshot](docs/images/gpu-operations-overview.jpg)

The screenshot and dashboard GPU cards describe their original runs; the linked reports retain later evidence separately.

## Hardware and reproduction

Recorded real-model profile: RTX 3080 **10 GiB**, driver 610.88, WSL/Linux, vLLM 0.34.0; cached Qwen2.5-3B-Instruct-AWQ revision `3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd`, AWQ/float16, seed 0, temperature 0, top-p 1, 16 output tokens, 1,024-token context, one sequence, eager mode and GPU fraction 0.55. This is a tested historical profile, not a general capacity guarantee.

**GPU startup is currently unresolved:** an earlier cache-allocation OOM was followed by an instrumented attempt interrupted during a WSL restart. Near-exhausted Windows commit was observed; the restart trigger remains unconfirmed. The CPU dashboard was manually restored with its existing checkout/database. A validated host-memory budget and real-model supervision/abort remain prerequisites for another trial. [Incident and host investigation](docs/WORKSTATION-INTERRUPTION-2026-12-11.md) · [OOM report](docs/WORKSTATION-STARTUP-FAILURE-2026-12-11.md) · [Windows/CPU monitoring fixtures](docs/WINDOWS-HOST-MONITOR.md).

Verify retained evidence without a GPU:

```bash
python -m rehearsal.workstation_audit
```

Expected exit **1** means verified consistency with release blocked; exit **2** means invalid evidence. This makes no model request or release-state change. [Audit guide](docs/WORKSTATION-EVIDENCE-AUDIT.md) · [Historical measurement commands and future-only final-run prerequisites](docs/QUALITY-EXPERIMENT-2026-12-07.md#reproduce) · [Tested revisions, commands and skips](docs/LOCAL-VERIFICATION.md).

## Open acceptance gates

- Independent review of the exact 30-pair labels and final paired evaluation; the owner kept this run pending.
- Viable GPU startup, host-memory budget and real-model supervision; representative English/Arabic documents, OCR/layout/retrieval and independent labels.
- A documented known-task caller contract or separately reviewed natural-request routing evaluation.
- Private-staging identity/isolation, real-model canary/rollback, ingress failover, representative/off-host database restore and audit retention.
- Application/platform/operations acceptance, intended-load SLOs, support ownership and a matched attributable cost comparison. **No private-serving cost advantage is claimed.**

[Every recorded compiler gate and next dependency](docs/ACCEPTANCE-HANDOFF.md) · [Exact staging access/configuration prerequisites](docs/PRODUCTION-READINESS.md#pending-private-staging-acceptance).

## Separate development follow-ups

The exposed-data [abstention](docs/ARABIC-ABSTENTION-DEVELOPMENT-2026-12-07.md) and [quantity experiments](docs/ARABIC-QUANTITY-DEVELOPMENT-2026-12-07.md) retain a failed v3 tradeoff and a v4 result of 60/60 exposed cases. These tuned successors do not replace the frozen candidate or establish independent quality. Their serving performance and fresh held-out acceptance remain unmeasured.

A separate [synthetic stress pack](docs/BILINGUAL-DEVELOPMENT-STRESS.md) adds 18 author-labelled bilingual development pairs with answerable controls and balanced citation positions. Labels are unreviewed; no model comparison ran, and the frozen acceptance corpus is unchanged. [Development label packet](docs/BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md).

## Further software and fixture evidence

| Boundary | Evidence and scope |
| --- | --- |
| Release controls | [Review binding, generation fencing, failed-run retention and checkpoints](docs/FINAL-QUALITY-PROVENANCE.md); synthetic eligible/failing promotion, persisted state, rollback and [canary restart consistency](docs/CANARY-RESTART-CONSISTENCY.md), with real-model staging pending |
| Gateway fault | [26/28 application attempts completed](docs/GATEWAY-CRASH-REHEARSAL.md); two deliberate losses retained, caller-selected warm peer |
| Database restore | [12 tables / four sequences / 11 rows verified](docs/POSTGRES-RESTORE-REHEARSAL.md); tiny same-host PostgreSQL fixture |
| Kubernetes | [Permanent archive, retained failures and offline replay](docs/EVIDENCE-INDEX.md#reproduce-without-a-model-or-cluster); protocol fixtures, not GPU/staging acceptance |

[Security](SECURITY.md) · [Operations](docs/OPERATIONS.md) · [Inference capabilities](docs/INFERENCE-CAPABILITIES.md) · [Complete evidence index](docs/EVIDENCE-INDEX.md)
