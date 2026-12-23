# Security and operations

## Environment progression

| Environment | Access, data and operational intent |
| --- | --- |
| Local | Local test backend and synthetic fixtures for contracts and release logic |
| GPU rehearsal | Short-lived authorized environment, restricted access and a synthetic benchmark |
| Hosted staging | Intended identity and network configuration, synthetic data, real alerts and rehearsed operational handover |
| Production | Approved workload and environment, named service owner, monitored rollout and signed acceptance |

## Security controls and verification

- Authenticate workloads and separate application, release and operations roles. Issue short-lived credentials through the target identity provider. Keep keys outside configuration and evidence.
- Restrict access to the serving plane, validate TLS, deny unnecessary egress, and grant least-privilege access to the model registry and telemetry. Verify these controls in the selected environment.
- Verify artifact integrity and model licensing before import. Review dependency and image findings and record remediation or an approved exception before release.
- Cap request size, queued requests, concurrent work and generated tokens. When capacity is exhausted, reject excess requests without creating an unbounded backlog.
- Record identity reference, outcome, request ID and revision without collecting prompts or completions in default observability. Validate log scrubbing with synthetic markers.
- Document data classification, approved processing boundaries and data retention with the responsible organization before real workloads enter the system.

## Monitoring and incident response

The [local health watcher](HEALTH-MONITORING.md) emits outage and recovery transitions as JSON lines and can persist them with local operator acknowledgements in an SQLite journal.

Measure end-to-end availability, accepted-request success, p95 time to first token, p95 total latency, queue age, token throughput, active revision, GPU utilization, GPU memory pressure and test spend. Separate rejected, timed-out, cancelled and completed requests. Track telemetry freshness. Alert the designated owner when the agreed service threshold is breached. Preserve the baseline measurements and alert acknowledgement as evidence.

| Incident | Operator response | Recovery evidence |
| --- | --- | --- |
| Candidate regression | Stop candidate traffic, restore the accepted revision, verify health and run bilingual smoke checks | Release IDs, traffic change, elapsed time and post-rollback metrics |
| Serving process exits | Observe readiness changing, restart or reschedule the service, then prove successful inference after reload | Timeline from failure to measured service return |
| GPU node lost | Activate replacement or standby capacity if approved. Pause admissions if usable capacity is unavailable | Observed recovery or documented unmet objective and action |
| Saturation or unreliable telemetry | Apply admission limits, inspect queue and GPU health, and freeze promotion while evidence is incomplete | Bounded errors, restored monitoring and alert receipt |
| Suspected data exposure | Pause affected traffic, restrict access, preserve approved audit evidence and notify the responsible security owner | Incident timeline and approved closure actions |

Stateless inference recovery relies on restoring configuration, approved model artifacts and credentials. Back up and test restore of the release manifests, deployment configuration and required operational records. Production SLOs, availability design, recovery time and data recovery objectives require owner agreement and observed validation.

## Cost boundary

Develop locally first. Budget one short GPU rehearsal and prepare images, fixtures and evidence collection in advance. Record provisioned duration, rates and attached-resource costs. Agree who shuts the environment down and when. If using an Azure VM, verify the deallocated state and separately check billable retained disks and related resources. Ongoing production capacity requires its own approved cost model.

Reference · [Azure VM billing states](https://learn.microsoft.com/azure/virtual-machines/states-billing)

For enrolled workload quotas, a dedicated metrics identity, and durable notification delivery, see [enterprise operations](ENTERPRISE-OPERATIONS.md).

## Inspecting the retained timeout without inference

Use the [pinned offline audit](RETAINED-TIMEOUT-AUDIT.md) to inspect the original archive and replay its blocking decision. Do not retry the failed serving workload or change timeouts to seek green. Caller-stage evidence remains separate from server/packet cause and private-staging recovery acceptance; archive expiry must remain visible as a blocker.

For the retained timeout, inspect the new server-correlation counts, positive controls and capture markers. A zero match in bounded files is not proof of non-receipt or a network cause. The original gate remains blocked; see [inspection scope](RETAINED-TIMEOUT-AUDIT.md).
