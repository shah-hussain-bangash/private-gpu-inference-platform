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

[Gateway setting validation](FINITE-GATEWAY-SETTINGS.md): provide a positive integer max_concurrent and finite positive numeric timeout_seconds. Infinity, NaN, booleans, string/None values and fractional concurrency fail startup; finite fractional timeout seconds remain supported. Reconcile configuration rather than bypassing the guard. No existing service was restarted.

[Release-action display refresh](RELEASE-REFRESH-COALESCING.md) preserves a refresh requested during another snapshot load. Verify the server's command receipt and refreshed revision/generation before acting again. This closes a stale-view schedule; it does not bypass a failed release gate or guarantee a deadline for a stalled panel fetch.

[Readiness fault handling](STRICT-READINESS-CONTRACT.md): inspect fixed non-boolean warnings or exception classes when a probe is unready. Existing candidate_unready guard actions retain stable and clear the canary/approval; an owned fixture verifies the same guard handles a later rollout. Do not infer real-worker recovery or restart an existing service from these synthetic results.

[Stalled delivery behavior](STREAM-DELIVERY-BOUND.md): with valid finite settings and cooperative operations, the existing timeout_seconds + 5 allowance closes stalled streams and runs admission cleanup in local/memory modes too. Treat partial output or a missing successful terminal frame as incomplete/unknown; do not automatically replay it. Real-worker/network acceptance remains open.

[Memory cleanup accounting](MEMORY-REQUEST-OWNERSHIP.md): pair limiter admission/completion using the same workload and fresh request ID. Repeated or unowned cleanup does not release capacity; normal completion preserves arrival-rate usage. Direct counter methods, reused IDs, restarts and distributed deduplication are outside this fix.

[Exact quality floors](EXACT-BILINGUAL-THRESHOLDS.md): retain the exact agreed decimal strings and run evaluation/release checks from the intended tested revision. The correction prevents rounded false acceptance; it does not revise historical reports or approvals. Final bilingual review and real-model execution remain pending.

## Invalid upstream completion sequences

Post-finish choices or invalid choice/finish fields produce the existing backend_failure outcome. Buffered callers receive 502; streaming callers must inspect the terminal event even when HTTP status is 200. Partial earlier text is not a successful answer. See [finish-state checks and reproduction](VLLM-FINISH-STATE.md); no timeout or quality gate is relaxed.

## Correct-answer recovery observations

Do not treat recovered readiness or a completed wrong answer as restored inference. The observer now requires correct baseline and post-outage answers, retains attempt/failure/inexact counts and identifies a pending request interrupted by its own deadline. External cancellation propagates. Historical reports missing correct-baseline evidence remain unaccepted; see [commands, fields and limits](CORRECT-ANSWER-RECOVERY.md).

## Ambiguous release reports

The direct release CLI returns exit 2 with no decision for duplicate-key, non-finite or otherwise invalid evidence. A valid quality failure still returns block/exit 1. Preserve original report bytes for investigation; do not normalize contradictory input into a passing report. See [commands and limits](STRICT-RELEASE-JSON.md).
