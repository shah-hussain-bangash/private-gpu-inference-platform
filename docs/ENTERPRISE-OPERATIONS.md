# Enterprise operations

This guide covers the SQLite gateway. For two replicas, shared quotas and signed GPU deployment, see [enterprise GPU staging](ENTERPRISE-STAGING.md). The Codespace workspace exercises them with CPU fixtures. Deploy the gateway on an approved private network before connecting real workloads or a monitoring endpoint.

## Workloads, isolation, and document verification

In `platform.json`, bind the exact identity-provider subject to a human-readable workload name. Use an issuer and audience restricted to this gateway. If any workload is configured, inference identities absent from the catalog receive HTTP 403 before the gateway contacts the model.

```json
{
  "workloads": [
    {
      "name": "nawa-documents",
      "subject": "replace-with-exact-application-subject",
      "max_inflight": 1,
      "requests_per_minute": 30,
      "max_output_tokens": 64
    }
  ]
}
```

Merge the workload section with the complete [managed configuration](MANAGED-RELEASES.md), then restart the gateway. Requests that exceed the per-workload rolling-minute or concurrency limit return HTTP 429 with a Retry-After value. An excessive requested output limit returns 422. Per-workload admission and rate counters are local to the single gateway process and reset on restart. Persisted observations record the configured workload label and outcomes without the identity-provider subject, prompts or completions. Quota rejections are visible in the outcome chart. No tenant owns a separate physical GPU allocation through this mechanism.

Verify an enrolled identity using the frozen bilingual procurement cases:

```bash
python -m rehearsal.workload_smoke --origin "$APPROVED_GATEWAY" > workload-check.json
```

Set `LOCAL_GATEWAY_TOKEN` through the approved credential mechanism. Use a quota that permits 24 synthetic requests for the rehearsal. The report records each case's status, request ID, revision, and exact-match result. In Codespaces, open **Workloads** to send a synthetic NAWA English or Arabic document and a second platform probe under an independent fixture identity. Direct NAWA production integration requires the application's deployment and organization-issued credentials.

## Central metrics and external alert delivery

For a dedicated scrape identity in staging, set `metrics_reader_only: true` and put a distinct identity-provider scope in `PLATFORM_METRICS_SCOPE`. The managed gateway requires introspection for this configuration. The dedicated identity has access to `GET /internal/operations/metrics` and no implicit release access. In a local rehearsal without this setting, the endpoint requires operator authentication.

Point an approved scraper at the private HTTPS origin and set its credential in the monitoring platform's approved secret store. The endpoint emits bounded-label Prometheus text gauges. The request and latency metrics represent a rolling five-minute observation window and can fall as observations expire. Do not use them as monotonic counters. The endpoint includes GPU service readiness, not device utilization. Collect GPU device samples separately. See the [Prometheus exposition format](https://prometheus.io/docs/instrumenting/exposition_formats/).

Set `PLATFORM_ALERT_WEBHOOK_URL` and `PLATFORM_ALERT_WEBHOOK_TOKEN` through environment configuration and your secret manager. This optional sender posts event IDs, the incident ID, severity, transition, signal, and an epoch timestamp to one fixed approved HTTPS collector. It does not send inference payloads, subject names, or approval notes. Configure egress and receiver authentication in staging. Confirm that the receiver deduplicates replays using `Idempotency-Key` and routes validated incidents to the on-call system.

The durable outbox retains pending deliveries across gateway restarts, retries transient failures up to six attempts, and preserves opening-before-resolution ordering per incident. A receiver URL change retains pending events for the previous receiver. The console and metrics show pending, delivered and failed counts for the active receiver. The drill workspace never sends notifications externally. A separately deployed availability monitor is still needed to detect loss of the gateway itself.

## Review artifacts and render a staging bundle

Stage approved model files locally in a self-contained directory. Generate a manifest and retain it in the approved artifact repository. Verify the same content before loading it:

```bash
python -m rehearsal.model_manifest /path/to/staged-model --runtime-image "$VLLM_IMAGE" > model-manifest.json
python -m rehearsal.model_manifest /path/to/staged-model --runtime-image "$VLLM_IMAGE" --verify model-manifest.json
```

The verifier checks SHA-256, file sizes, file paths, and the immutable runtime image reference. Record the reviewed manifest's digest in the release catalog. This does not check an external registry signature or independently attest what a remote endpoint serves.

Render a bundle from the real platform JSON and an immutable gateway image, then validate it with your existing cluster's API:

```bash
python -m deploy.managed_stage --config platform.json --namespace "$PRIVATE_NAMESPACE" --image "$GATEWAY_IMAGE" > managed-stage.yml
kubectl apply --dry-run=server -f managed-stage.yml
```

The renderer validates named workloads and HTTPS upstream origins. It produces the gateway ConfigMap, Deployment, internal Service, and deny-by-default network policy. Cluster provisioning, approved upstream serving endpoints, private TLS ingress, egress permissions, the namespace, Secret, and persistent volume remain deployment inputs. No resources are provisioned by the rendering command.

## Backup and restore evidence

Run the helper against the live SQLite store from an approved backup job or host. Supply a new destination on an approved restricted volume:

```bash
python -m rehearsal.state_backup --source "$PLATFORM_STATE_DB" --destination /restricted-backups/release-state-2026-12-03.sqlite
```

The helper takes a consistent read-only snapshot, verifies a copy can restore independently, and publishes the original validated snapshot without overwriting an existing file. Retain the printed checksum and store backups with your usual encrypted storage and retention controls. For a production restore, use your organization's change and recovery runbook and rehearse restoring into replacement infrastructure.

## Deployment boundaries

The CPU workspace demonstrates local admission, durable releases, metrics, and synthetic workloads. The enterprise renderer adds the shared-state staging deployment described in the [enterprise GPU staging guide](ENTERPRISE-STAGING.md). Use [production readiness](PRODUCTION-READINESS.md) to archive measured results from the approved target environment.

## Validation errors and stale approval

The [revalidation failure fix](VALIDATION-ERROR-REVOCATION.md) records unexpected evaluator errors as failed validations, clears the previous approval and preserves a sanitised audit event. Promotion requires successful revalidation. Revocation applies after the failed transaction commits; process termination and in-flight cross-replica reservation are separate concerns. The original failed regression is retained; SQLite and isolated PostgreSQL checks remain distinct from real-model acceptance.

## Cancellation during validation

The [evaluation cancellation follow-up](VALIDATION-CANCELLATION.md) attempts one durable failed-validation record before propagating cancellation, tolerates repeated cancellation during that write and preserves a newer replica decision. Storage failure is reported without claiming revocation. Process termination, cancellation outside evaluation and in-flight cross-replica reservation remain separate boundaries.

## Approval invalidation before revalidation

The [cross-replica startup fix](REVALIDATION-START.md) clears any earlier approval in the durable store before calling the evaluator, with a `validate_start` event and generation advance. This supersedes earlier notes that the prior approval remains available throughout evaluation. Clients must read actual generations; initial validation is unchanged. This is not an exclusive evaluation lease and does not change the frozen quality criteria.
