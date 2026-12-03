# Private GPU Inference & Reliability Platform

Architecture and production delivery plan for privately serving an open-weight language model. The first workload is bilingual Arabic–English document evaluation using synthetic data. The objective is to measure service quality, GPU capacity, cost and recovery, then make an evidence-backed hosting decision.

**Status** · CPU fixture serving, container build, Kubernetes admission, live network enforcement and release rollback verified in [GitHub Actions](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46917399142). A separate [real-model CPU baseline](docs/BILINGUAL-EVALUATION.md#real-model-cpu-baseline) completed all 18 requests. Real GPU validation and production acceptance are pending.

**Start here:** [Full Operations Console in the private Codespace](https://cuddly-sniffle-69xxrrxwr744f5r-8000.app.github.dev/ops/operations/#overview) · [Interactive portfolio walkthrough](https://cuddly-sniffle-69xxrrxwr744f5r-8000.app.github.dev/portfolio/) · [Architecture case study and verified evidence](docs/CASE-STUDY.md).

The walkthrough runs English and Arabic probes, validates a deliberately regressed candidate, promotes a passing candidate, checks restart persistence, and rolls back. It offers downloadable rehearsal evidence and distinguishes CPU fixture results from pending GPU staging. For a local walkthrough, start the browser demo below and open `/portfolio/`.

## Durable releases

The managed gateway persists the active model, candidate approvals, rollback target, and release history. It supports separate application and operator identities and evaluates an isolated candidate over its real serving interface before promotion.

Run the complete CPU demonstration with `python -m rehearsal.managed_loopback` after installing dependencies. See [durable releases](docs/MANAGED-RELEASES.md) for the API, two-GPU deployment, and Kubernetes staging configuration.

## GPU operations console

The [operations console](docs/OPERATIONS-CONSOLE.md) adds persistent traffic telemetry, readiness and SLO views, revision controls, release audit history, and saved bilingual benchmark reports. Run the complete synthetic workspace with `python -m uvicorn rehearsal.operations_demo:create_app --factory --host 127.0.0.1 --port 8000`, then open `/ops/operations/#sign-in`. Use the sample username `demo` and password `gpu-demo`, or select **Use demo credentials** to fill both fields before signing in.

## Enterprise operations

See [enterprise operations](docs/ENTERPRISE-OPERATIONS.md) for workload enrollment and quotas, synthetic bilingual document probes, metrics and alert delivery, staging bundle rendering, model manifest verification, and SQLite backup.

## Production readiness

Run the [production-readiness workflow](docs/PRODUCTION-READINESS.md) to collect real NVIDIA/vLLM measurements, recovery and attributable-cost evidence, and staging identity and restore results. The Operations Console can archive the evidence for the deployed Git revision.

Use the [enterprise staging runbook](docs/ENTERPRISE-STAGING.md) for the signed PostgreSQL-backed gateway, private NVIDIA cluster blueprint, recurring quality and budget checks, and external integration setup.

## Open the browser demo

After installing the dependencies, start the dashboard from a Git checkout.

```bash
python -m uvicorn rehearsal.dashboard_app:create_app --factory --host 127.0.0.1 --port 8000
```

Open the root URL at `http://127.0.0.1:8000/`. In GitHub Codespaces, open the forwarded address for **port 8000** and keep its visibility **Private**. The dashboard runs synthetic English and Arabic requests and the isolated CPU release rehearsal. It uses the existing gateway and release tooling with disposable test data. The dashboard factory is for the fixture demo. The regular inference factories continue to serve the authenticated API.

## Run locally

Python 3.11 or newer. Install the pinned dependencies, set a disposable local token, and run the server on loopback.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export LOCAL_GATEWAY_TOKEN=local-dev-only
python3 -m uvicorn platform_local.gateway:create_app --factory --host 127.0.0.1 --port 8000
```

Send a request to the deterministic test backend.

```bash
curl --fail-with-body http://127.0.0.1:8000/v1/chat/completions \
  -H "Authorization: Bearer $LOCAL_GATEWAY_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"model":"local-test","messages":[{"role":"user","content":"مرحبا"}],"stream":true}'
```

Set `stream` to `false` to get a single JSON result. The local response schema is specific to this gateway. `/healthz` and `/readyz` expose local status, and `/metrics` requires the local token. Keep the dev server on loopback and use synthetic inputs.

Run checks with `python3 -m unittest discover -s tests -v`. See [local verification](docs/LOCAL-VERIFICATION.md) for the test scope and remaining checks.

To rehearse a model release, follow [local validation, promotion and rollback](docs/LOCAL-RELEASE.md).

For model response quality, see the [frozen bilingual evaluation](docs/BILINGUAL-EVALUATION.md). Compare measured results with the [hosting decision review](docs/HOSTING-COMPARISON.md).

For the next hardware session, see [vLLM serving and benchmark rehearsal](docs/GPU-REHEARSAL.md), [serving recovery drill](docs/RECOVERY-DRILL.md) and [session evidence capture](docs/SESSION-EVIDENCE.md).

For cluster preparation, see [Kubernetes GPU rehearsal](docs/KUBERNETES-REHEARSAL.md).

To reproduce the full GPU-free workflow from a checkout, see the [one-command loopback rehearsal](docs/LOOPBACK-REHEARSAL.md).

For operating the rehearsal, see [health transition monitoring and incident acknowledgement](docs/HEALTH-MONITORING.md).

| Document | What it covers |
| --- | --- |
| [Requirements and delivery plan](docs/DELIVERY.md) | Scope, responsibilities, dependencies, implementation sequence and approval gates |
| [System and data architecture](docs/ARCHITECTURE.md) | Request, model release and benchmark paths, API contracts, data lifecycle and design decisions |
| [Security and operations](docs/OPERATIONS.md) | Identity, isolation, telemetry, cost controls, incident response and recovery |
| [Acceptance and benchmark protocol](docs/ACCEPTANCE.md) | Reproducible evaluation, release gates, failure drills and evidence templates |

The case study records the architecture decisions and measured CPU rehearsal results. The private-versus-managed hosting decision requires comparable real workload measurements. The evidence aligns with AI Platform Engineer and Cloud AI Solutions Architect interviews, including roles benchmarked by the [Rackspace AI Platform Solutions Architect description](https://www.linkedin.com/jobs/view/4456720254/). Report results with the exact environment and scope tested.
