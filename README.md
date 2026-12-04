# Private GPU Inference & Reliability Platform

![GPU Operations sign-in with a GPU image on the left and the credential form on the right](docs/images/gpu-operations-sign-in.jpg)

**Sign-in.** Open the CPU demo with the sample credentials.

![GPU Operations portal showing the serving revision, release timeline, and incident status](docs/images/gpu-operations-overview.jpg)

**Operations portal.** Monitor inference, releases, and incidents.

![Production Readiness showing the staging evidence checklist and release gates](docs/images/gpu-operations-production-readiness.jpg)

**Production readiness.** Track GPU measurements, failover, security, cost, and sign-off.

![Production capabilities catalog showing verified CPU workflows and checks that need staging evidence](docs/images/gpu-operations-capabilities.jpg)

**Capabilities.** Browse all 17 entries and see which ones still need staging evidence.

GPU Operations is a portfolio project for private language model serving and release reliability. The CPU demo uses synthetic English and Arabic document tasks.

[Run the demo](#run-the-cpu-demo) · [Read the architecture case study](docs/CASE-STUDY.md) · [Browse the full console source](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/tree/feature/durable-private-gpu-platform)

## What to try

1. Run English and Arabic probes and inspect their outcomes.
2. Validate the regressed candidate. Its Arabic citation regression blocks promotion.
3. Promote a passing candidate, verify persistence after a gateway restart, and roll back to the stable revision.
4. Open the audit history or export the rehearsal evidence to see the sequence and the Git revision tested.

The guided walkthrough runs this sequence in an isolated rehearsal. The full Operations Console also exposes individual release actions, request diagnostics, an incident drill, synthetic benchmarks, GPU fleet status, and evidence intake.

## Run the CPU demo

Use Python 3.11 or newer.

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

## Architecture at a glance

```mermaid
flowchart LR
    app["Document application"] --> gateway["Private inference gateway"]
    gateway --> workers["Model revisions"]
    gateway <--> release["Release state and audit"]
    operator["Operations Console"] --> gateway
```

The gateway applies identity and admission controls before routing requests to the active revision. Release decisions and audit events persist in shared PostgreSQL in the enterprise staging configuration.

## Evidence and deployment status

| Area | What is available |
| --- | --- |
| Bilingual serving and release controls | [CPU and Kubernetes CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47135650754) verifies the fixture workflow, including blocked releases and rollback. |
| Shared release state | [Enterprise staging CI](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/47135650776) exercises the shared PostgreSQL gateway workflow. |
| Real-model CPU baseline | A separate [bilingual CPU run](docs/BILINGUAL-EVALUATION.md#real-model-cpu-baseline) completed 18 requests. |
| Real GPU workstation rehearsal | [RTX 3080 results](docs/RTX3080-WORKSTATION-REHEARSAL.md) record vLLM serving, GPU telemetry, restart recovery, and the bilingual quality decision. |
| GPU staging and production acceptance | Pending. The [evidence checklist](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/feature/durable-private-gpu-platform/docs/PRODUCTION-READINESS.md) covers real NVIDIA/vLLM quality, latency, throughput, recovery, cost, and operational sign-off. |

## Technical documentation

| Guide | What it covers |
| --- | --- |
| [System architecture](docs/ARCHITECTURE.md) | Request paths, trust boundaries, and model release design |
| [Architecture decisions](docs/ARCHITECTURE-DECISIONS.md) | Hosting options, data placement, recovery objectives, and accountable owners |
| [Durable releases](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/feature/durable-private-gpu-platform/docs/MANAGED-RELEASES.md) | Candidate validation, route changes, rollback, and audit |
| [Operations console](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/feature/durable-private-gpu-platform/docs/OPERATIONS-CONSOLE.md) | Workloads, telemetry, incident response, benchmarks, and shift handover |
| [Enterprise staging runbook](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/feature/durable-private-gpu-platform/docs/ENTERPRISE-STAGING.md) | Signed deployment, private GPU infrastructure, identity, monitoring, and shared state |
| [Hosting comparison](docs/HOSTING-COMPARISON.md) | Reproducible private-versus-managed inference comparison |
