# Requirements and delivery plan

## Charter

Provide an internal inference endpoint for one approved application and one open-weight model. Demonstrate isolation, a controlled release, measurable performance and operational recovery. Use the resulting evidence to choose between a private runtime and a managed endpoint for workloads that meet the relevant data-handling requirements.

| ID | Requirement | Acceptance |
| --- | --- | --- |
| R1 | Authenticated internal generation API with bounded input, output, queued work and concurrency | A1–A3 |
| R2 | Reproducible workload, pinned runtime and documented bilingual quality | A4–A5 |
| R3 | Observable capacity, cost and service reliability | A5, A8–A9 |
| R4 | Reviewed model promotion and rollback | A6 |
| R5 | Recovery from process failure and documented node-loss behavior | A7, A10 |
| R6 | Approved production ownership, support and data handling | A10 |

First release includes one application, one model family, one inference engine, a private gateway and one tested GPU environment. Later production options include multiple replicas and failure domains when the availability requirement warrants them. Training, agent orchestration, a management portal and commercial multi-tenancy are outside the first release.

## Delivery sequence and gates

| Phase | Work | Exit evidence |
| --- | --- | --- |
| 0. Design review | Review this baseline, freeze the first workload, agree success criteria and assign owners | Reviewed architecture and identified dependencies |
| 1. Local implementation | Build the app-to-gateway contract, policy boundaries, test backend, telemetry and release workflow | Local CI and repeatable acceptance checks A1–A3 |
| 2. Measured GPU rehearsal | Pin the model and GPU stack, run bilingual evaluation, capacity tests, release and recovery drills | A4–A9 with observed values and a cost receipt or explicitly estimated rental cost |
| 3. Hosted staging | Exercise organization identity, intended networking, secrets, alert ownership and deployment controls with synthetic data | Environment evidence, tested access and verified runbooks |
| 4. Production introduction | Onboard one approved application in the target environment. Launch within agreed capacity and monitor a defined operating period | Service owner sign-off, documented support and A10 review |
| 5. Ongoing operation | Track SLOs and cost, review incidents, plan capacity and repeat rollback and restore drills after material changes | Periodic service review and named owners for outstanding actions |

## Responsibilities and open decisions

The platform owner owns architecture and delivery. The application owner defines useful output and client behavior. Security approves identity and data boundaries. The operations owner accepts alerts, incident response and release support. The budget owner approves any spend and teardown window. A second reviewer verifies rollout evidence where the organization can provide one. Actual owner names and approvals are pending.

Resolve before the relevant test or release: approved GPU access and spend ceiling, model revision and license, supported GPU memory and runtime, frozen benchmark dataset and evaluator, approved region and retention, identity provider, traffic profile, release thresholds and availability objective. Cloud selection follows measured requirements and approved access. Local implementation can begin without a cloud subscription after the design review.

## Portfolio evidence

Present the decision in three minutes: workload and constraints, two hosting options, measured trade-offs, recovery result, remaining risks. Publish synthetic fixture provenance and redacted benchmark summaries. Include test dates, environment, revisions and personal contribution. Keep organizational approvals and operational records in their approved locations.
