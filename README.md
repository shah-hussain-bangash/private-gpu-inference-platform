# Private GPU Inference & Reliability Platform

Private document inference needs an answer-quality gate as well as a healthy endpoint. This project provides an authenticated inference gateway, English–Arabic evaluation, bounded serving measurements, durable release controls and an operator console.

**Status: local portfolio demonstration; overall quality release blocked.** The frozen candidate passes the exposed workstation challenge. Independent label review and the fresh held-out run remain pending at the owner's request. Private staging and enterprise acceptance have not been demonstrated.

The [final review guard](docs/FINAL-QUALITY-PROVENANCE.md#held-out-review-metadata-and-capture-binding) validates the exact corpus approval and binds its captured metadata to the run before allowing local quality acceptance. It checks provenance consistency; actual independent review remains required.

[Experiment and reproduction](docs/QUALITY-EXPERIMENT-2026-12-07.md) · [Release decision](evidence/quality-release-decision.json) · [Paired error analysis](docs/BILINGUAL-ERROR-ANALYSIS.md) · [Verification](docs/LOCAL-VERIFICATION.md) · [Quality evidence consistency](docs/QUALITY-EVIDENCE-INTEGRITY.md) · [Staging prerequisites](docs/PRODUCTION-READINESS.md#pending-private-staging-acceptance)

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

Same cached Qwen2.5-3B-Instruct-AWQ weights, RTX 3080 10 GiB, vLLM 0.34.0, temperature 0, top-p 1, 16 output tokens and 1,024-token context. The candidate changes prompt rules only.

| Dataset | Baseline EN | Candidate EN | Baseline AR | Candidate AR |
| --- | --- | --- | --- | --- |
| Development | 9/9 | 9/9 | 9/9 | 9/9 |
| Old holdout, now exposed regression data | 11/12 | 12/12 | 10/12 | 10/12 |
| Exposed workstation challenge | 8/9 | 9/9 | 5/9 | 9/9 |
| Fresh held-out v2 | Pending | Pending | Pending | Pending |

All 120 paired quality requests completed. Candidate challenge citations and abstentions each scored 3/3 in each language, with no challenge regressions. The old Arabic holdout retains an extraction error and has a **new unsafe abstention regression**; unchanged aggregate accuracy hides that regression. These small synthetic sets use task categories supplied by the evaluator and do not establish real document quality.

The agreed final gate requires at least 8/9 per language on the challenge, every challenge citation and abstention correct, no challenge regressions, and at least 27/30 per language plus all 10 citations and 10 abstentions per language on the fresh set. Every request must complete. Thresholds were not lowered.

## Serving and recovery

Four load profiles completed **120/120** requests using repeated exposed questions. Candidate completion p95 was **276.600 ms** at concurrency 1 and **481.136 ms** at concurrency 2, versus baseline **208.261 ms** and **317.680 ms**. Candidate throughput was **5.478** and **7.189 requests/s**. Longer prompts incurred a latency and throughput cost.

Two owned vLLM restarts recovered successful inference after **25.6624 s** and **26.1293 s** from observed unready; the temporary gateway remained live. Peak sampled device memory was **8,227 MiB**, including other applications. These brief workstation observations do not establish a production SLO or isolated model allocation. [Full measurements](evidence/quality-serving-recovery.json).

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

Real-model evidence used cached AWQ 3B weights on an RTX 3080 with 10 GiB VRAM, driver 610.88 and WSL/Linux. GPU memory fraction was 0.55, eager mode and one active sequence. This configuration is evidence for this short workload only. CPU or Kubernetes fixtures cannot substitute for GPU results. Follow the [exact commands](docs/QUALITY-EXPERIMENT-2026-12-07.md#reproduce) using separately owned processes.

## Open acceptance gates

- Independent review of the exact 30-pair labels and final paired evaluation; the owner kept this run pending.
- Representative English/Arabic documents, OCR/layout, retrieval and independent labels; task routing without oracle metadata.
- Private staging identity, isolation, real-model canary/rollback, gateway failover, isolated PostgreSQL restore and audit retention.
- Application, platform and operations acceptance, intended-load SLOs and support ownership.
- Matched attributable private-versus-managed costs. No cost advantage is claimed.

[Security](SECURITY.md) · [Operations](docs/OPERATIONS.md) · [Inference capabilities](docs/INFERENCE-CAPABILITIES.md) · [Enterprise staging](docs/ENTERPRISE-STAGING.md) · [Historical GPU rehearsal](docs/RTX3080-WORKSTATION-REHEARSAL.md) · [Kubernetes fixture evidence](docs/KUBERNETES-REHEARSAL.md)

## Separate development follow-ups

These variants use exposed data and do not replace the frozen v1 release candidate.

| Development variant | Old holdout EN / AR | Challenge EN / AR | Finding |
| --- | --- | --- | --- |
| bilingual-conflict-v2-dev | 12/12 / 11/12 | 9/9 / 9/9 | Recovered unsafe Arabic abstention |
| bilingual-fields-v3-dev | 12/12 / 12/12 | 9/9 / 8/9 | Failed: traded one extraction miss for another |
| bilingual-fields-v4-dev | 12/12 / 12/12 | 9/9 / 9/9 | Recovered remaining exposed miss without regressions |

Fresh independent evaluation and private staging remain pending; overall release remains blocked. Read the [abstention experiment](docs/ARABIC-ABSTENTION-DEVELOPMENT-2026-12-07.md) and [quantity experiments, including the failed attempt](docs/ARABIC-QUANTITY-DEVELOPMENT-2026-12-07.md). No serving-performance claim is added for these successors.

## Isolated database restore verification

The [restore integrity runbook](docs/POSTGRES-RESTORE-REHEARSAL.md) adds content and sequence checks, unsafe-target refusal and a disposable PostgreSQL CI fixture. This covers a separate database-recovery boundary; it does not close held-out quality, private staging, off-host retention, gateway failover or full service recovery gates. The first disposable CI restore passed on 12 tables and four sequences, with post-restore synthetic requests and corruption controls. This was a tiny same-host fixture; see the runbook and PR #19 for measured timing, tested revisions and remaining acceptance limits.

## Gateway process fault evidence

The [gateway crash runbook](docs/GATEWAY-CRASH-REHEARSAL.md) now records the interrupted stream, intentional failed probe, caller-directed standby, replacement state and rollback. The local SQLite fixture completed 26/28 application attempts, including two observed fault losses; it is not a zero-downtime or production ingress claim. Real-model quality and private staging acceptance remain pending.

The same controlled gateway crash also passed with a dedicated PostgreSQL CI database: 26/28 application attempts completed, including the two recorded fault losses; first exact caller-selected standby response was 0.0634 seconds. This is a separate same-host fixture observation, not a matched timing comparison with the local SQLite run. The runbook retains its aggregate report and checksum provenance.
