# Private GPU Inference & Reliability Platform

[Current development status and prioritized acceptance backlog](docs/DEVELOPMENT-STATUS.md) distinguish verified software, simulations, historical model evidence and pending acceptance. Current [CPU switchback acceptance failure](docs/KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md) remains blocked; passing software checks do not establish recovery. Recent serving/release/operations fixes: [validated staging observations and evidence intake](docs/STAGING-EVIDENCE-INTAKE.md), [logical restore checks and bounded copy tools](docs/SQLITE-RESTORE-INTEGRITY.md), [durable primary replay intents](docs/DURABLE-EVIDENCE-CHECKS.md), [bounded stalled-client delivery](docs/STREAM-DELIVERY-DEADLINE.md) and [strict basic-gateway readiness](docs/READINESS-PROBE-FAILURES.md#basic-gateway-readiness--21-december-2026).

Private document inference needs correct answers and reliable serving. I built an authenticated gateway, English–Arabic evaluation, durable release controls and an operations console to make both measurable.

**Local portfolio demonstration; quality release blocked.** The frozen candidate improves the exposed challenge but retains an unsafe Arabic abstention regression. Independent label review is pending (0/30 pairs), final held-out inference is paused, GPU startup feasibility is unresolved, and private staging/enterprise acceptance are unproven.

[Evidence index](docs/EVIDENCE-INDEX.md) · [Capability matrix](docs/CANDIDATE-CAPABILITY-MATRIX.md) · [Engineering case study](docs/ENGINEERING-CASE-STUDY.md) · [Acceptance handoff](docs/ACCEPTANCE-HANDOFF.md)

## My contribution

I implemented the inference gateway and operator workflows, investigated bilingual citation/abstention errors, froze a candidate and acceptance policy, and recorded GPU quality, load and worker-restart observations. I retained failed experiments and blocked release when quality, provenance or serving evidence was insufficient. The repository demonstrates engineering work and its limits; it does not claim an accepted production deployment.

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

The local CPU demonstration uses synthetic responses and SQLite. The enterprise design uses restricted identities, signed catalogs, private workers and shared PostgreSQL. Intended-deployment enforcement and acceptance remain open. [Detailed architecture](docs/ARCHITECTURE.md).

## Bilingual quality: historical model evidence

Measured source `7c8e6c993227b6029a39aabfe42b0c3336c26254`, 11 December 2026: baseline `task-routed` versus frozen candidate `bilingual-fewshot-v1`, with the same cached model and workstation settings. Only prompt rules differ. [Reproduction and paired errors](docs/WORKSTATION-REPEAT-2026-12-11.md) · [Error analysis](docs/BILINGUAL-ERROR-ANALYSIS.md).

| Dataset | Baseline EN | Candidate EN | Baseline AR | Candidate AR |
| --- | --- | --- | --- | --- |
| Exposed development | 9/9 | 9/9 | 9/9 | 9/9 |
| Old holdout, now exposed regression data | 11/12 | 12/12 | 10/12 | 10/12 |
| Exposed workstation challenge | 8/9 | 9/9 | 5/9 | 9/9 |
| Fresh held-out v2, 30 cases per language | Pending | Pending | Pending | Pending |

All 120 quality requests completed, reusing 60 case IDs in 30 bilingual pairs across two variants. These are not 120 independent samples. Challenge citations and abstention-category cases scored 3/3 per language for the candidate, with no challenge regressions. The unchanged Arabic old-holdout total hides citations improving **3/4 → 4/4** while required abstentions fall **2/2 → 1/2**; one extraction error remains.

These small synthetic sets are exposed, use evaluator-supplied task categories and lack independent semantic adjudication. Tuned development successors and author-labelled stress examples do not replace the frozen candidate or demonstrate generalization. [Separate development evidence](docs/BILINGUAL-DEVELOPMENT-STRESS.md).

The frozen gate requires challenge **≥8/9 per language**, every citation/abstention correct and no challenge regression; fresh held-out **≥27/30 per language**, including all 10 citation and 10 abstention cases. Every baseline/candidate request must complete. [Policy, dataset identities and review prerequisites](docs/ACCEPTANCE-HANDOFF.md#next-local-acceptance-steps).

## Serving and recovery: separate evidence

Historical shared RTX 3080 workload, at the same December 11 source:

| Measurement | Baseline | Frozen candidate |
| --- | --- | --- |
| Completion p95, concurrency 1 / 2 | 145.530 / 302.327 ms | 169.612 / 301.288 ms |
| Throughput, concurrency 1 / 2 | 9.025 / 10.162 requests/s | 7.900 / 8.457 requests/s |

Four profiles completed 120/120 measured load requests, plus 12 warmups. Fixed-order, short runs on a shared GPU do not establish a speedup or production SLO. Peak sampled device memory during load was 8,958 MiB, including other applications; it is not attributable whole-run model memory. Three semaphore warnings remain unresolved.

Two owned worker-restart trials recorded correct post-outage answers **27.9569 / 25.0660 seconds** after observed unready, with the temporary gateway live. **Baseline correctness was not recorded**, so these historical trials cannot retrospectively pass the current recovery criterion. They are not gateway failover, database restoration, full-service recovery or production RTO. [Historical measurements](docs/WORKSTATION-REPEAT-2026-12-11.md#serving-observations) · [Baseline evidence limitation](docs/RECOVERY-CORRECTNESS.md).

Software checkpoint `2d7710f49375ff9969f697fa324e88690434eaf0` (17 December): all three CI workflows passed **990 tests each**, with **4/4/7 documented skips** and 79% engineering coverage. Browser, lint, configured types, image-security and CPU Kubernetes checks passed; dedicated PostgreSQL quota, rollback and revocation commands each passed two tests without skips. [Exact source/merge, workflows and skips](evidence/gpu-intake-ci-50005141143.json).

The [current acceptance checkpoint](docs/ACCEPTANCE-CHECKPOINT-2026-12-17.md) reruns offline gates at that source: retained evidence consistency is verified, while release remains **blocked**. Historical challenge success does not fill missing fresh held-out observations or independent review. Earlier Kubernetes timeout failures remain archived and unresolved; later green fixtures do not repair them. No new model, capacity or recovery measurement was taken. [Failure archive and replay](docs/FAILED-REHEARSAL-AUDITS.md).

## Run the local CPU demonstration

Python 3.11+ on Linux or WSL; no GPU required. Choose an unused port if 8000 is occupied and preserve existing services.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock.txt
python -m uvicorn rehearsal.operations_demo:create_app --factory --host 127.0.0.1 --port 8000
```

Open the [Operations Console](http://127.0.0.1:8000/ops/operations/), select **Use demo credentials**, then **Sign in**. The [guided walkthrough](http://127.0.0.1:8000/portfolio/) shows failed validation, eligible-fixture promotion, persistence and rollback. These links require the server on the same machine and its selected port; they are not a hosted service.

![Synthetic operations console; sanitized historical screenshot](docs/images/gpu-operations-overview.jpg)

The screenshot and GPU cards represent their original runs, not current workstation readiness.

The console **Development phases** view (`#roadmap`) and portal **Development phases** section (`#development-phases`) show the seven remaining phases, local-work filters, prerequisites and evidence links. [Screenshots and scope](docs/DEVELOPMENT-PHASES-UI.md). These are planning views; unfinished model and staging acceptance remain pending.

## Hardware and offline verification

The historical model profile used RTX 3080 **10 GiB**, WSL/Linux, driver 610.88, vLLM 0.34.0 and cached Qwen2.5-3B-Instruct-AWQ revision `3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd`: AWQ/float16, seed 0, temperature 0, top-p 1, output 16, context 1,024, one sequence, eager mode, GPU fraction 0.55. This does not guarantee the configuration currently fits.

Later startup attempts hit a cache-allocation OOM and an interruption during a WSL restart. Severe Windows commit pressure was observed; the restart cause remains unconfirmed. A validated host budget and real-model ownership/monitoring/abort checks are prerequisites for another authorized attempt. [OOM](docs/WORKSTATION-STARTUP-FAILURE-2026-12-11.md) · [Interruption](docs/WORKSTATION-INTERRUPTION-2026-12-11.md) · [Bounded experiment prerequisites](docs/BOUNDED-STARTUP-EXPERIMENT.md).

```bash
python -m rehearsal.workstation_audit
```

Expected exit **1**: retained evidence is internally consistent and release remains blocked. Exit **2**: invalid evidence. This offline audit starts no model and changes no release state. [Audit guide](docs/WORKSTATION-EVIDENCE-AUDIT.md) · [Tests, commands and skips](docs/LOCAL-VERIFICATION.md).

Repository-local documentation links are a separate offline software gate:

```bash
python -m rehearsal.documentation_links
```

Expected exit **0**; missing targets/Markdown anchors return **1**. External URLs are skipped. [Checker scope and regression evidence](docs/DOCUMENTATION-LINK-CHECK.md).

## Implemented controls and acceptance limits

| Area | Reviewable evidence | Remaining boundary |
| --- | --- | --- |
| Evaluation | [Frozen admission](docs/FROZEN-RELEASE-ADMISSION.md), [sampler validation](docs/SAMPLER-EVIDENCE-INTEGRITY.md) | Independent labels, fresh final run and intended-deployment enforcement |
| Releases | [Bound approvals](docs/RELEASE-EVIDENCE-BINDING.md), [process-owned approvals](docs/PROCESS-OWNED-APPROVALS.md), [local smoke](docs/LOCAL-SMOKE-COMPLETION.md) | Primary replay-intent controls tested locally; intended rollout, storage-failure-domain and real-model promotion/rollback acceptance pending |
| Serving | [Stream contract](docs/UPSTREAM-STREAM-CONTRACT.md), [usage integrity](docs/USAGE-ACCOUNTING-INTEGRITY.md), [idempotent cleanup](docs/WORKLOAD-COMPLETION-OWNERSHIP.md) | Live worker compatibility, loaded identity and intended workload acceptance |
| Documents | [Known-task contract](docs/KNOWN-TASK-CONTRACT.md), [synthetic journey](docs/SYNTHETIC-DOCUMENT-JOURNEY.md), [completion](docs/DOCUMENT-COMPLETION-ENVELOPE.md), [failure correlation](docs/DOCUMENT-FAILURE-CORRELATION.md) | Authorized real sources, external IAM, model/task quality and independent review |
| Supervision and recovery | [CPU watchdog](docs/EXTERNAL-WATCHDOG-BRIDGE.md), [recovery deadlines](docs/RECOVERY-DEADLINE-ACCOUNTING.md), [gateway fixture](docs/GATEWAY-CRASH-REHEARSAL.md), [database restore fixture](docs/POSTGRES-RESTORE-REHEARSAL.md) | Real-model supervision, ingress/off-host/full-service recovery pending |
| Traffic evidence | [Correlation](docs/CORRELATION-EVIDENCE-INTEGRITY.md), [strict traffic gate](docs/PROMOTION-TRAFFIC-GATE.md), [failure-path audits](docs/FAILED-REHEARSAL-AUDITS.md) | Historical TCP causes unresolved; protocol fixtures do not accept staging |

## Open acceptance gates

- Independent review of the exact 30-pair labels, followed by explicit resumption of the paused final comparison.
- Viable GPU startup and supervised real-model execution; representative documents, retrieval/OCR/layout and independently reviewed task quality.
- Approved private HTTPS environment, identity/isolation, real-model canary/rollback, ingress failover, representative/off-host database restore and audit retention.
- Application/platform/operations acceptance, intended-load SLOs, named ownership and a matched attributable cost comparison. **No private-serving cost advantage is claimed.**

[Exact staging access/configuration prerequisites](docs/PRODUCTION-READINESS.md#pending-private-staging-acceptance) · [Security](SECURITY.md) · [Operations](docs/OPERATIONS.md) · [Complete capability and evidence map](docs/CANDIDATE-CAPABILITY-MATRIX.md)
