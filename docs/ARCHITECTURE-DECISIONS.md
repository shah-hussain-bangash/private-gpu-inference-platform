# Enterprise architecture decisions

The application, platform, security, and operations owners must approve these deployment decisions for the intended workload. The repository provides an implemented reference design and repeatable tests. Approval applies to the deployment and revision named in its evidence.

| Decision | Baseline and alternatives | Owner and acceptance evidence |
| --- | --- | --- |
| Private model serving | Use private vLLM for the first deployment. Evaluate an approved managed endpoint on the same synthetic dataset, model where comparable, concurrency, and billing scope. | Application and platform owners approve separate English and Arabic quality floors, p95 and throughput targets, and cost per 1,000 successful requests. Revisit the hosting choice when a comparable measured run supports it. |
| Serving availability | Use redundant gateways backed by shared PostgreSQL. Run a zonal pilot for a limited workload or a regional deployment with sufficient GPU quota, independent workers, and verified storage topology. | Platform and operations owners approve the failure domain, capacity headroom, and recovery objectives. Record interrupted calls, successful calls, worker replacement time, and restore time in a scoped drill. |
| Data location and retention | Keep application payload processing inside the approved serving boundary. Record the actual locations of data, backups, audit archives, and telemetry exporters. Approve egress destinations and retention separately for each data class. | Application data owner and security owner approve a deployment-specific data flow and location inventory. Verify negative network and role tests, trace redaction, backup placement, and retention settings. |
| Release and identity governance | Verify signed catalogs, pin images and model manifests, use separate workload and release roles, and preserve rollback capacity. Introduce new artifacts with a staged rollout and independent review. | Security and release owners approve signer custody, role mapping, deployment runner, and change record. Rehearse key rotation, candidate rejection, promotion, and rollback. |

## Validation and ownership

| Owner | Evidence to attach before approval |
| --- | --- |
| Application | An English/Arabic NAWA check correlated with the completed gateway request IDs and serving revision. |
| Platform | A signed deployment receipt and NVIDIA/vLLM run with exact model and image digests, hardware, load profile, and separate bilingual scores. |
| Security | Role isolation, denied network paths, organization sign-in, off-host archive controls, and a reviewed image vulnerability report. |
| Operations | Observed paging receipt, failure and recovery timeline, isolated restore, agreed maximum interruption and data loss, and a signed handover. |
| Budget | Approved billing export and attributable cost for the exact workload and measurement window. |

Link evidence to a Git revision and deployment in the [production readiness review](PRODUCTION-READINESS.md). Keep source reports, acceptance thresholds, and owner sign-off in the team’s approved evidence store.

## Engineering release and upgrade policy

- Branch CI exercises the CPU and Kubernetes rehearsal, shared PostgreSQL, Chromium sign-in and release flow, selected Python lint and type checks, and a branch coverage floor. The container build applies patches to its digest-selected Debian base. The container job records the resulting image ID, a CycloneDX SBOM, and a vulnerability report. Fixable high and critical image findings block that job.
- The default reviewer release is a versioned GitHub prerelease from tested `main`. The publish workflow checks the exact commit for passing CI jobs. A reviewer release documents fixture behavior and carries its staging status.
- Runtime profiles have separate hash-locked dependencies. Regenerate them from the corresponding input files with `uv pip compile --universal --python-version 3.11 --generate-hashes INPUT -o OUTPUT` and review version changes before merging.
- Operations schema migrations execute in version order within the store transaction. Existing databases are adopted through idempotent migrations. A startup presented with a newer or inconsistent operations ledger fails closed. Before a staging rollout, take and test an isolated restore. Choose a compatible application rollback for additive changes and use an approved restore plan for any incompatible schema change.
