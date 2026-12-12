# Private GPU Inference & Reliability Platform

Private document inference needs an answer-quality gate as well as a healthy endpoint. This project provides an authenticated inference gateway, English–Arabic evaluation, bounded serving measurements, durable release controls and an operator console.

**Status: local portfolio demonstration; overall quality release blocked.** The frozen candidate passes the exposed workstation challenge. Independent label review and the fresh held-out run remain pending at the owner's request. Private staging and enterprise acceptance have not been demonstrated.

Start with the [evidence and release-gate index](docs/EVIDENCE-INDEX.md) for measured results and retained failures. The [acceptance handoff](docs/ACCEPTANCE-HANDOFF.md) lists the remaining gates and next dependencies, separating console smoke checks from frozen final-quality acceptance.

**Latest model-startup attempt — 11 December:** [instrumented startup was interrupted during a WSL restart](docs/WORKSTATION-INTERRUPTION-2026-12-11.md) at source `bf1ec59`; the cause is unconfirmed and the final report/cleanup receipt is missing. No inference request ran. The existing CPU dashboard was manually restored using its unchanged checkout/database. Further GPU startup is pending workstation investigation.

A [read-only host-event follow-up](docs/WORKSTATION-INTERRUPTION-2026-12-11.md#host-event-follow-up) found Windows commit usage at **99.79%**, with **254.168 MiB** remaining just before the interruption. This identifies host-memory pressure, not a proven restart cause or model-attributable footprint. Host-memory budgeting and monitoring outside WSL remain prerequisites for another GPU trial.

The [Windows host-memory journal and freshness guard](docs/WINDOWS-HOST-MONITOR.md) retain observations outside WSL and hold on stale, missing, mismatched or ended observations. CPU fixtures verify owned-observer loss, synthetic staleness and explicit timer wait receipts; simulated cleanup uncertainty blocks successful completion. Real-model budget/admission/abort integration remains pending, and the signal has no workload or release authority.

The earlier [driver-reported cache-allocation OOM](docs/WORKSTATION-STARTUP-FAILURE-2026-12-11.md) at `9cb5699` remains unresolved. Frozen settings were unchanged. The [last successful repeat](docs/WORKSTATION-REPEAT-2026-12-11.md) retains 120 exact exposed-quality reproductions and 120/120 completed load requests; these are historical results. The fresh held-out set remains unqueried.

The [offline startup diagnostic](docs/WORKSTATION-STARTUP-FAILURE-2026-12-11.md#offline-allocation-path-inspection) records current allocator-source hashes and compares retained traceback lines without GPU activity. The error is consistent with failure after the built-in cache-emptying retry; the allocation cause remains unresolved.

A [query-only CUDA probe](docs/WORKSTATION-STARTUP-FAILURE-2026-12-11.md#query-only-cuda-capability-observation) reported VMM support and 2 MiB granularity. A separate [2 MiB create/release control](docs/CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md) succeeded. Neither reproduces model-cache pressure or resolves startup readiness.

A [conditional allocation-profile check](docs/CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md#conditional-profile-follow-up) found RDMA/FABRIC attributes both false. The inspected no-export branch selected the same zero-flag profile; one more 2 MiB control succeeded. No RDMA-on allocation was exercised and the OOM remains unexplained.

[Experiment and reproduction](docs/QUALITY-EXPERIMENT-2026-12-07.md) · [Blocked historical replay](evidence/quality-baseline-prompt-replay.json) · [Paired error analysis](docs/BILINGUAL-ERROR-ANALYSIS.md) · [Verification history](docs/LOCAL-VERIFICATION.md) · [Staging prerequisites](docs/PRODUCTION-READINESS.md#pending-private-staging-acceptance)

## My contribution

I built the gateway and operations workflows, investigated Arabic citation and abstention failures, froze a candidate and quality policy, and collected reproducible workstation measurements. I retained failed experiments and an unsafe Arabic regression in the evidence. This demonstrates engineering decisions and their limits; it does not claim an accepted production deployment.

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

The local demo uses synthetic CPU fixtures and SQLite. The enterprise design uses restricted identities, signed catalogs, private workers and shared PostgreSQL. The offline workstation decision is a separate evidence tool; its policy still needs integration and acceptance in the intended deployment. [Architecture](docs/ARCHITECTURE.md).

## Quality results

These are the last successful exposed-data results. The latest startup failure produced no new baseline/candidate scores, load profile or recovery trial.

An [offline shortcut check](docs/BILINGUAL-ERROR-ANALYSIS.md#prompt-only-shortcuts-on-exposed-data--11-december) shows why required-abstention scores need answerable controls: always `UNKNOWN` passes all seven required cases per language while withholding all three answerable controls. This is dataset diagnosis, not a new model result.

A [task-routing audit](docs/BILINGUAL-ERROR-ANALYSIS.md#task-routing-cues-and-oracle-prefix-assumptions--12-december) confirms that a simple cue rule matches all exposed task categories (30/30 per language), yet matches only 3/8 deliberately selected stress cases per language. These are routing diagnostics, not model scores; the existing results remain conditional on evaluator-supplied task categories.

Same cached Qwen2.5-3B-Instruct-AWQ weights, RTX 3080 10 GiB, vLLM 0.34.0, temperature 0, top-p 1, 16 output tokens and 1,024-token context. The candidate changes prompt rules only.

| Dataset | Baseline EN | Candidate EN | Baseline AR | Candidate AR |
| --- | --- | --- | --- | --- |
| Exposed development | 9/9 | 9/9 | 9/9 | 9/9 |
| Old holdout, now exposed regression data | 11/12 | 12/12 | 10/12 | 10/12 |
| Exposed workstation challenge | 8/9 | 9/9 | 5/9 | 9/9 |
| Fresh held-out v2 | Pending | Pending | Pending | Pending |

All 120 paired quality requests completed. Candidate challenge citations and abstentions each scored 3/3 in each language, with no challenge regressions. The old Arabic holdout retains an extraction error and has a **new unsafe abstention regression**; unchanged aggregate accuracy hides that regression. These small synthetic sets use task categories supplied by the evaluator and do not establish real document quality.

The [11 December repeat](docs/WORKSTATION-REPEAT-2026-12-11.md#bilingual-quality-and-regressions) reproduced every retained output and the same unsafe regression. Repeated exposed cases add reproducibility evidence, not independent quality samples or label acceptance.

The agreed final gate requires at least 8/9 per language on the challenge, every challenge citation and abstention correct, no challenge regressions, and at least 27/30 per language plus all 10 citations and 10 abstentions per language on the fresh set. Every request must complete. Thresholds were not lowered.

## Serving and recovery

The latest four load profiles completed **120/120** measured requests plus 12 warmups. Candidate completion p95 was **169.612 / 301.288 ms** at concurrency 1 / 2, versus baseline **145.530 / 302.327 ms**. Candidate throughput was **7.900 / 8.457 requests/s**, below baseline **9.025 / 10.162**. This single fixed-order workstation run does not establish a production SLO or a code speedup across dates.

Two owned vLLM restarts recovered exact inference after **27.9569 / 25.0660 s** from observed unready, with the temporary gateway live. Peak sampled device memory during load was **8,958 MiB**, including other applications. Three semaphore warnings remain; a [CPU follow-up](docs/SEMAPHORE-WARNING-2026-12-11.md) demonstrates automatic cleanup despite the warning, while the actual vLLM cause stays unresolved. These are worker restarts, not gateway failover or full-service recovery. [Latest measurements and limits](docs/WORKSTATION-REPEAT-2026-12-11.md) · [Original December 7 measurements](docs/QUALITY-EXPERIMENT-2026-12-07.md).

## Run the local CPU demonstration

Use Python 3.11+ on Linux or WSL. No GPU is required for the fixture demo.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock.txt
python -m uvicorn rehearsal.operations_demo:create_app --factory --host 127.0.0.1 --port 8000
```

Open [Operations Console](http://127.0.0.1:8000/ops/operations/), select **Use demo credentials**, then **Sign in**. The [guided walkthrough](http://127.0.0.1:8000/portfolio/) demonstrates blocked validation, gated promotion, persistence and rollback with disposable fixtures. If port 8000 is occupied, choose an unused port and preserve the existing service. Local addresses work on the machine running the server.

![Existing synthetic operations console; historical screenshot](docs/images/gpu-operations-overview.jpg)

This sanitised screenshot is from the existing synthetic console. The new experiment is linked as file evidence; dashboard historical GPU cards still describe their original run.

## Hardware and reproduction

Verify the retained evidence without a GPU using `python -m rehearsal.workstation_audit`. Expected exit **1** means verified evidence with release still blocked; exit **2** means invalid evidence. The [audit guide](docs/WORKSTATION-EVIDENCE-AUDIT.md) explains the hash checks, current gate ledger, CI artifact and limits. It makes no model requests or release-state changes.

The [direct quality compilers](docs/FINAL-QUALITY-PROVENANCE.md#strict-json-at-direct-quality-cli-boundaries) reject duplicate JSON keys and non-finite numbers before assessment. Invalid input returns exit 2 with no decision JSON; valid blocked evidence retains exit 1. Input errors omit private paths.

The [paired-error diagnostic](docs/BILINGUAL-ERROR-ANALYSIS.md#strict-json-at-the-diagnostic-boundary) also rejects ambiguous JSON; its valid exit 0 means diagnostic completion, even when regressions exist.

The [final runner checkpoints completed evaluation runs](docs/FINAL-QUALITY-PROVENANCE.md#completed-evaluation-progress-checkpoints) as blocked progress. This preserves earlier results if later evaluation/final saving fails; it adds no automatic resume. Actual held-out execution remains pending review.

The [report path guard](docs/FINAL-QUALITY-PROVENANCE.md#report-storage-parent-and-symlink-boundary) checks actual storage parents and resolved destinations, including file-symlink cases. Continue using fresh private report paths outside the checkout.

Real-model evidence used cached AWQ 3B weights on an RTX 3080 with 10 GiB VRAM, driver 610.88 and WSL/Linux. GPU memory fraction was 0.55, eager mode and one active sequence. This configuration is evidence for this short workload only. CPU or Kubernetes fixtures cannot substitute for GPU results. Follow the [exact commands](docs/QUALITY-EXPERIMENT-2026-12-07.md#reproduce) using separately owned processes.

## Open acceptance gates

- Independent review of the exact 30-pair labels and final paired evaluation; the owner kept this run pending.
- Representative English/Arabic documents, OCR/layout, retrieval and independent labels; task routing without oracle metadata.
- Private-staging identity/isolation, real-model canary/rollback, ingress failover, representative/off-host PostgreSQL restore and audit retention.
- Application, platform and operations acceptance, intended-load SLOs and support ownership.
- Matched attributable private-versus-managed costs. No cost advantage is claimed.

[Security](SECURITY.md) · [Operations](docs/OPERATIONS.md) · [Inference capabilities](docs/INFERENCE-CAPABILITIES.md) · [Enterprise staging](docs/ENTERPRISE-STAGING.md) · [Historical GPU rehearsal](docs/RTX3080-WORKSTATION-REHEARSAL.md) · [Kubernetes fixture evidence](docs/KUBERNETES-REHEARSAL.md)

## Separate development follow-ups

These variants use exposed data and do not replace the frozen v1 release candidate.

The [development plan preflight](docs/DEVELOPMENT-PLAN-PREFLIGHT.md) rejects invalid, repeated or fresh-corpus selections before model startup. [Development source attribution](docs/DEVELOPMENT-PLAN-PREFLIGHT.md#development-source-attribution) binds policy, revision and fingerprints to the runner checkout; neither control adds held-out acceptance.

[Failed development attempts](docs/DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts) retain primary/cleanup failures and completed cohorts with atomic checkpoints; software fault tests add no new quality or GPU measurement.

| Development variant | Old holdout EN / AR | Challenge EN / AR | Finding |
| --- | --- | --- | --- |
| bilingual-conflict-v2-dev | 12/12 / 11/12 | 9/9 / 9/9 | Recovered unsafe Arabic abstention |
| bilingual-fields-v3-dev | 12/12 / 12/12 | 9/9 / 8/9 | Failed: traded one extraction miss for another |
| bilingual-fields-v4-dev | 12/12 / 12/12 | 9/9 / 9/9 | Recovered remaining exposed miss without regressions |

Fresh independent evaluation and private staging remain pending; overall release remains blocked. Read the [abstention experiment](docs/ARABIC-ABSTENTION-DEVELOPMENT-2026-12-07.md) and [quantity experiments, including the failed attempt](docs/ARABIC-QUANTITY-DEVELOPMENT-2026-12-07.md). No serving-performance claim is added for these successors.

## Further software and fixture evidence

| Boundary | Evidence and limits |
| --- | --- |
| Database restore | [12 tables / four sequences / 11 rows verified](docs/POSTGRES-RESTORE-REHEARSAL.md) in a tiny disposable PostgreSQL fixture; no off-host or full-service recovery claim. |
| Gateway process fault | [26/28 application attempts completed](docs/GATEWAY-CRASH-REHEARSAL.md), retaining two deliberate fault losses. Caller-selected warm standby; no production ingress or zero-downtime claim. |
| Kubernetes trace consistency | [Permanent archive and offline replay commands](docs/EVIDENCE-INDEX.md#reproduce-without-a-model-or-cluster). Prior timeouts remain retained and unexplained. |
| Final-run evidence controls | [Review binding, failure retention, atomic reports and blocked pre-start checkpoint](docs/FINAL-QUALITY-PROVENANCE.md), plus [source checkout binding](docs/FINAL-QUALITY-PROVENANCE.md#source-checkout-binding). Software/temporary-file checks; final model evaluation remains pending. |
| Owned runtime lifecycle | [Owned handles/logs preserved through cancellation, with bounded post-kill confirmation](docs/OWNED-RUNTIME-LIFECYCLE.md). Fourteen mocked checks plus two disposable CPU-child cleanup fixtures; no new GPU or inference-restart measurement. |
| Serving source attribution | [Git status/revision and fingerprints bind to the runner checkout](docs/SERVING-SOURCE-PREFLIGHT.md). Disposable Git/mocked-startup checks; original performance measurements are unchanged. |
| Serving failure evidence | [Atomic checkpoints and separate primary/cleanup failures](docs/SERVING-SOURCE-PREFLIGHT.md#retaining-serving-failures-and-partial-results). Mocked pipeline tests; no new GPU, load or recovery observations. |

A separate [owned-GPU semaphore trace](docs/WORKER-SEMAPHORE-TRACE-2026-12-11.md) correlated one shutdown warning with a model-loading progress-bar lock and observed successful automatic unlink. The finalizer/unregister cause remains open; this adds no quality or performance samples.
