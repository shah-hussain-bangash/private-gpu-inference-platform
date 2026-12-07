# Private GPU Inference & Reliability Platform

![GPU Operations sign-in with a GPU image on the left and the credential form on the right](docs/images/gpu-operations-sign-in.jpg)

**Sign-in.** Open the CPU demo with the sample credentials.

![GPU Operations dashboard showing Operator attention, bilingual demo traffic, and production readiness](docs/images/gpu-operations-overview.jpg)

**Operations portal.** Prioritize operator actions, inspect inference traffic, and review production readiness. The screen shows two synthetic demo probes.

![Production Readiness showing the staging evidence checklist and release gates](docs/images/gpu-operations-production-readiness.jpg)

**Production readiness.** Track GPU measurements, failover, security, cost, and sign-off.

![Production capabilities catalog showing verified CPU workflows and checks that need staging evidence](docs/images/gpu-operations-capabilities.jpg)

**Capabilities.** Search all 17 entries and open the corresponding control or staging check.

GPU Operations is a portfolio project for private language model serving and release reliability. The CPU demo uses synthetic English and Arabic document tasks.

[Run the demo](#run-the-cpu-demo) · [See the RTX 3080 results](docs/RTX3080-WORKSTATION-REHEARSAL.md) · [Check open work](#open-work-before-production) · [Releases](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/releases)

## What to try

1. Run English and Arabic probes and inspect their outcomes.
2. Validate the regressed candidate. Its Arabic citation regression blocks promotion.
3. Promote a passing candidate, verify persistence after a gateway restart, and roll back to the stable revision.
4. Open the audit history or export the rehearsal evidence to see the sequence and the Git revision tested.

The guided walkthrough runs this sequence in an isolated rehearsal. The Operations Console also exposes individual release actions, request diagnostics, an incident drill, synthetic benchmarks, GPU fleet status, and evidence intake. Open **GPU evidence** to compare the recorded workstation load profiles and bilingual prompt runs, and download the archive.

## Run the CPU demo

Use Python 3.11 or newer. On Windows with WSL, run these commands in the **Ubuntu terminal** in VS Code.

```bash
git clone https://github.com/shah-hussain-bangash/private-gpu-inference-platform.git
cd private-gpu-inference-platform
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock.txt
python -m uvicorn rehearsal.operations_demo:create_app --factory --host 127.0.0.1 --port 8000
```

| View | Open after starting the server |
| --- | --- |
| Guided portfolio walkthrough | [127.0.0.1:8000/portfolio/](http://127.0.0.1:8000/portfolio/) |
| Full Operations Console | [127.0.0.1:8000/ops/operations/](http://127.0.0.1:8000/ops/operations/#sign-in) |
| Inference playground | [127.0.0.1:8000/](http://127.0.0.1:8000/) |

For the console, select **Use demo credentials**, then **Sign in**. In your own GitHub Codespace, open the forwarded port **8000** and keep the port private. The CPU demo uses deterministic fixtures and synthetic inputs.

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| The page only shows `{"status":"alive"}` | You opened the health endpoint. Open `/ops/operations/#sign-in` for the console or `/portfolio/` for the walkthrough. |
| Connection refused or port already in use | Check the Uvicorn terminal for startup errors. Leave it running. If port 8000 is in use, start the demo on an available port and use that same port in the URL. |
| The local link works on one computer only | `127.0.0.1` opens the service on the computer running it. For Codespaces, use the private forwarded URL from **Ports**. |
| A Codespaces URL returns 502 | Confirm the Codespace and Uvicorn are running and the forwarded port matches the one Uvicorn is listening on. |
| The sign-in form requests an operator token | You opened a managed gateway. Use its organization sign-in or an issued operator token. For sample credentials, start the CPU demo with the factory above. |
| An imported readiness report is rejected | Check that the report’s full Git revision matches the deployed gateway revision. Follow the [report format and archive steps](docs/PRODUCTION-READINESS.md#compile-and-archive). |

## Architecture at a glance

![The document application and operations console connect to the private inference gateway, which routes to model revisions and reads and writes release state and audit records.](docs/images/gpu-operations-architecture.png)

The gateway applies identity and admission controls before routing requests to the active revision. Release decisions and audit events persist in shared PostgreSQL in the enterprise staging configuration.

## Evidence and deployment status

| Area | What is available |
| --- | --- |
| Bilingual serving and release controls | [CPU and Kubernetes CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47135650754) verifies the fixture workflow, including blocked releases and rollback. |
| Shared release state | [Enterprise staging CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47135650776) exercises the shared PostgreSQL gateway workflow. |
| Real-model CPU baseline | A separate [bilingual CPU run](docs/BILINGUAL-EVALUATION.md#real-model-cpu-baseline) completed 18 requests. |
| Real GPU workstation rehearsal | The [RTX 3080 results](docs/RTX3080-WORKSTATION-REHEARSAL.md) record 80/80 completed load-test requests and 40.949 seconds from an observed serving outage to successful inference in one restart drill. |
| Bilingual quality | The [RTX 3080 replay](docs/RTX3080-WORKSTATION-REHEARSAL.md#paired-replay-on-5-december-2026) completed 72/72 requests across four prompt variants. The best result was 8/9 English and 5/9 Arabic. All four variants missed the promotion gate. |

## Open work before production

| Gap | What closes it |
| --- | --- |
| Bilingual model quality | Agree English and Arabic thresholds, including citation and abstention checks. Evaluate the selected model on a fresh set with representative document layouts. |
| Private staging and real-model release | Run the approved Kubernetes deployment with stable and candidate serving workers. Record a small canary, promotion or block decision, and rollback evidence for the deployed revision. |
| Identity, isolation and alerting | Verify organization sign-in, separate operator, workload and metrics permissions, private network paths, and alert delivery to the designated on-call team. |
| Recovery and retention | Exercise gateway failover, restore shared PostgreSQL into an isolated target, and verify access to the independent audit archive. Record recovery time and request outcomes. |
| NAWA application integration | In staging, match the application’s inference request ID and model revision to a completed gateway telemetry record. The local synthetic integration has its own [NAWA portfolio notes](https://github.com/shah-hussain-bangash/nawa-document-intelligence-portfolio#rtx-3080-evidence-rehearsal). |
| Cost and sign-off | Compare private and managed serving over a matched workload and attributable billing window. Obtain application, platform and operations acceptance. |

Use [Production readiness](docs/PRODUCTION-READINESS.md) to record deployment-specific evidence. Use the [NAWA acceptance checklist](docs/NAWA-PILOT-ACCEPTANCE.md) to capture staging results and workplace pilot measurements. See [PR #5](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/5) for the portfolio release review and [Releases](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/releases) for published tags.

## Local inference improvements

The gateway includes a standard text-chat response mode and model discovery, optional tokenizer-based context checks and token budgets, separate reader/validator/promoter permissions, independent model deployments, and durable cumulative metrics. Configuration and compatibility limits are in [Inference capabilities](docs/INFERENCE-CAPABILITIES.md).

Run `python -m rehearsal.local_acceptance` on Linux/WSL for a disposable bilingual fixture, release and process-recovery report. These are synthetic protocol checks. Fresh real-model quality and live staging acceptance remain separate, pending evidence.

## Technical documentation

| Guide | What it covers |
| --- | --- |
| [System architecture](docs/ARCHITECTURE.md) | Request paths, trust boundaries, and model release design |
| [Architecture decisions](docs/ARCHITECTURE-DECISIONS.md) | Hosting options, data placement, recovery objectives, and accountable owners |
| [Durable releases](docs/MANAGED-RELEASES.md) | Candidate validation, route changes, rollback, and audit |
| [Operations console](docs/OPERATIONS-CONSOLE.md) | Workloads, telemetry, incident response, benchmarks, and shift handover |
| [Enterprise staging runbook](docs/ENTERPRISE-STAGING.md) | Signed deployment, private GPU infrastructure, identity, monitoring, and shared state |
| [Hosting comparison](docs/HOSTING-COMPARISON.md) | Reproducible private-versus-managed inference comparison |
