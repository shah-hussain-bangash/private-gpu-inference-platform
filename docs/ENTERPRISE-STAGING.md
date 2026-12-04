# Enterprise GPU staging

The shared-state deployment connects two Kubernetes gateway replicas to a dedicated PostgreSQL database. Release mutations and quota leases use database transactions. Each gateway selects the active revision from shared state. A dedicated IdP scope protects Prometheus metrics. The demo dashboard continues to use CPU fixtures and SQLite.

## Prepare staging

1. Review `deploy/gke/main.tf` for a private GKE cluster with two gateway nodes and a bounded, autoscaling NVIDIA L4 pool. Run `terraform init`, `terraform validate`, and `terraform plan` from `deploy/gke` using approved project, zone, VPC, private subnet, ranges and node identity. Obtain approval for the plan before provisioning. The default cluster is zonal. Set `regional_zones` to at least three zones in the selected region to plan a regional cluster. Confirm GPU availability and quota in every selected zone. Treat a change from zonal to regional hosting as a separately planned cluster migration.
2. Provide a dedicated TLS-enabled PostgreSQL database with its approved failover and backup policy, private DNS, trusted certificates, a private gateway HTTPS route, approved network authorization, read-only model volumes, and the assigned organization identity provider. Choose storage that can be mounted by all configured GPU replica nodes. Keep the gateway egress policy closed except for approved DNS, IdP, PostgreSQL, model endpoints, trace collection and paging destinations. Configure egress for scheduled jobs to reach their approved endpoints.
3. Build the gateway from a digest-pinned Debian-based Python image with `--build-arg PLATFORM_REQUIREMENTS=requirements-enterprise.txt`. Push it to the approved private registry and reference the resulting image digest. For workstation use, run `python -m pip install --require-hashes -r requirements-enterprise.lock.txt` in the operator environment.
4. Set `PLATFORM_POSTGRES_DSN` in `managed-inference-credentials`. Use a restricted database role scoped to this platform, `sslmode=verify-full`, and a trusted root certificate mounted with the trust resources. Supply distinct application, release and metrics scopes. Configure the IdP endpoint and all other credentials using [enterprise operations](ENTERPRISE-OPERATIONS.md). In `managed-inference-trust`, mount the independently distributed catalog trust anchor as `catalog.pem` and the model TLS trust chain as `upstream-ca.pem`.
5. Use the explicit [model manifest CLI](ENTERPRISE-OPERATIONS.md) for each staged model. Set `model_digest` in the reviewed platform JSON to the SHA-256 of the exact manifest file, prefixed with `sha256:`. Put those exact bytes in the corresponding ConfigMap under the key `model.json`. Use read-only model volumes and limit changes at the underlying storage. Give each worker a TLS Secret with `tls.crt` and `tls.key`, plus an authentication Secret with `token`. Match each configured HTTPS origin with the certificate and the gateway's upstream token. For in-cluster workers, use the Service DNS identity and applicable TLS SAN.

## Publish and render an approved catalog

Sign the exact `platform.json` bytes with your authorized Ed25519 signer and keep the private key out of the cluster and repository. The signature file contains the base64 encoding of the detached 64-byte signature. Publish `platform.json` and `catalog.sig` as one restricted OCI artifact and retain the registry digest. Use an independently distributed public key for verification.

Set the application owner's optional task floors in `category_minima` using `extraction`, `citation`, or `abstention` as keys and positive decimal strings up to `"1"` as values. Each configured floor applies independently to English and Arabic. Changing a floor invalidates earlier candidate approvals. The renderer passes these floors to the scheduled probe. Use the matching `--minimum-extraction`, `--minimum-citation`, or `--minimum-abstention` flags in manual probes and readiness reviews. Scheduled checks also grade each observed task and language within each sampled revision. A revision with no sample for a task and language has no per-revision grade for that group.

```bash
python -m rehearsal.signed_registry --reference "$CATALOG_AT_DIGEST" \
  --public-key "$TRUSTED_PUBLIC_KEY" --destination reviewed-catalog
python -m deploy.enterprise_stage --config reviewed-catalog/platform.json \
  --signature reviewed-catalog/catalog.sig --public-key "$TRUSTED_PUBLIC_KEY" \
  --namespace "$PRIVATE_NAMESPACE" --image "$GATEWAY_AT_DIGEST" \
  --origin "$PRIVATE_GATEWAY_ORIGIN" --gpu-targets gpu-targets.json > enterprise-stage.yml
kubectl apply --dry-run=server -f enterprise-stage.yml
```

The renderer checks the signature and the GPU runtime digests. Every GPU worker verifies the model manifest against the signed SHA-256 and then verifies the mounted files before serving. The deployment requires a signature and shared-state credentials at startup. The stable and rollback revisions must remain configured until their retention period ends. Wait for the complete gateway rollout before promoting any newly configured candidate. SQLite snapshots require a separately planned migration if you need to carry over historical state into a new PostgreSQL database.

Before connecting a cluster, verify the same bundle and record its manifest checksum with:

```bash
python -m deploy.apply_enterprise --offline-check \
  --config reviewed-catalog/platform.json --signature reviewed-catalog/catalog.sig \
  --public-key "$TRUSTED_PUBLIC_KEY" --gpu-targets gpu-targets.json \
  --namespace "$PRIVATE_NAMESPACE" --image "$GATEWAY_AT_DIGEST" \
  --origin "$PRIVATE_GATEWAY_ORIGIN" --expected-revision "$REVIEWED_GIT_SHA"
```

The offline check verifies the catalog signature, requires the reviewed Git revision, validates the renderer inputs, and prints the manifest checksum. Use the server-side dry run to verify Kubernetes admission after the cluster is available.

A GPU targets file maps each in-cluster revision to its pinned image, model PVC, manifest ConfigMap, TLS Secret and token Secret. It may specify a replica count and a private trace endpoint. Start with enough quota for both stable and candidate revisions.

```json
{
  "stable": {
    "image": "registry.example/vllm@sha256:<64-hex-character-image-digest>",
    "model_pvc": "stable-model-pvc",
    "manifest_configmap": "stable-model-manifest",
    "tls_secret": "stable-model-tls",
    "auth_secret": "stable-model-auth",
    "replicas": 1
  }
}
```

## Enable browser organization sign-in

Register a confidential OAuth client with your existing introspection identity provider. Allow the exact callback at `https://PRIVATE_GATEWAY/operations/identity/callback` and configure the client to request the release operator scope and return an access token accepted by the gateway's introspection endpoint. Use a dedicated private HTTPS gateway origin.

| Gateway secret variables | Value |
| --- | --- |
| `PLATFORM_BROWSER_SSO` | `1` enables the organization sign-in button |
| `PLATFORM_SSO_ORIGIN` | Canonical HTTPS gateway origin, without any path |
| `PLATFORM_SSO_AUTHORIZATION_ENDPOINT`, `PLATFORM_SSO_TOKEN_ENDPOINT` | Approved HTTPS authorization and token endpoints |
| `PLATFORM_SSO_CLIENT_ID`, `PLATFORM_SSO_CLIENT_SECRET` | The confidential client's credentials |
| `PLATFORM_SSO_SCOPES` | Space-separated OAuth scopes including the gateway release operator scope |
| `PLATFORM_SSO_ENCRYPTION_KEY` | A Fernet key held in the secret store and shared by gateway replicas |

The browser uses an opaque secure session cookie. The gateway encrypts the provider access token in its shared database and checks operator authorization through introspection. Rotating the encryption key invalidates existing browser sessions. Keep the existing release-token flow available for operational recovery.

## Deploy from an approved runner

The manual **Approved enterprise staging deployment** workflow runs from `main`. Configure required reviewers and branch restrictions on the `enterprise-staging` GitHub environment. Register an isolated runner labeled `gpuops-staging` with private Kubernetes API access and a namespace-scoped deployment identity. Configure the repository environment's `GPUOPS_DEPLOYMENT_DIR`, `GPUOPS_KUBE_CONTEXT`, `GPUOPS_NAMESPACE`, `GPUOPS_ORIGIN`, and digest-pinned `GPUOPS_GATEWAY_IMAGE`. Place the reviewed catalog, detached signature, independently sourced public key, and GPU targets in the deployment directory.

The workflow checks that the signed catalog names the Git revision selected for deployment, then performs a server-side dry-run. Select **apply** only after approval to deploy and wait for worker and gateway rollouts. The existing gateway secrets, model volumes, node-driver setup, and private ingress are independently managed prerequisites.

For demand-based autoscaling, replace the worker's fixed `replicas` with `"autoscaling": {"min_replicas": 2, "max_replicas": 4, "target_waiting_requests": 2}`. Configure a trusted metrics adapter to expose the vLLM waiting-request metric as `gpuops_vllm_waiting_requests` per worker pod. Verify metric availability, quota, readiness and scale-down behavior under load. Use a minimum of two replicas with independent nodes for a zone-failure drill in the regional topology.

## Connect observability and paging

- Point authenticated Prometheus scraping at `/internal/operations/metrics` with the dedicated metrics credential. Restrict the scrape target and keep credential files in the approved secret store.
- Deploy NVIDIA DCGM Exporter on the GPU nodes. Use the scrape job names `private-inference-gateway` and `private-inference-dcgm` with the supplied `deploy/enterprise-monitoring.yml` rules. Include kube-state-metrics for the scheduled job alerts. Have Alertmanager send to your existing paging and escalation service. The gateway HTTPS outbox can deliver incident transitions separately.
- Set `PLATFORM_OTLP_TRACES_ENDPOINT` to the approved HTTPS OTLP/HTTP trace endpoint including its trace path. Point the selected vLLM builds at their approved collectors using the appropriate OTLP protocol. Verify that gateway and vLLM spans share a trace ID on a synthetic request, and verify both components' trace data settings before connecting user workloads.

## Roll out a candidate with a traffic split

Add a `canary` section to the signed platform catalog and roll the configuration out to every gateway replica before starting a split. The default `max_percent` is zero. Shared PostgreSQL is required for replicas to observe the same rollout and measurements.

```json
{
  "canary": {
    "max_percent": 25,
    "duration_seconds": 900,
    "minimum_samples": 20,
    "success_percent": 99,
    "p95_ms": 2000
  }
}
```

1. Validate the candidate against the bilingual release dataset. In **Release control**, enter a starting share of 1–5% and select **Start canary**. The gateway randomly assigns eligible requests using a server-generated request ID. Assignment is per request and provides no session affinity.
2. Review the count, success rate and p95 for the current stage. Capacity and quota rejections do not count as candidate executions. A higher split or full promotion requires a passing stage with enough samples. A split change begins a new measurement window and preserves the original expiry. The sample count comes from retained gateway observations.
3. Select **Stop canary** at any time. The guard also stops a rollout when the candidate is unready, crosses its configured quality limits or expires. Expiry routes new requests to the stable revision immediately. A stopped rollout requires fresh validation. Requests already in progress finish on their assigned revision.
4. After a successful stage, promote through the same release controls. The previous stable revision remains available for rollback. Audit history records split changes, stops and the measured promotion evidence.

API clients use `POST /internal/releases/canary` with `revision` and `percent`, or `DELETE /internal/releases/canary` to stop. Both require a release-operator credential and the current `X-Release-Generation` header. Read rollout evidence in `GET /internal/operations/overview`.

## Run end-to-end checks

| Workflow | What to record |
| --- | --- |
| Release | Run `python -m rehearsal.quality_cycle` with the gateway origin and independent English and Arabic floors. For an approved promotion add `--candidate REVISION`. Supply separate enrolled synthetic and release-operator tokens. The candidate is checked in isolation, then exercised after switching. The generation-guarded rollback runs on a failed post-promotion probe. Use this command for synthetic-only releases. When signed canary routing is enabled, use the staged controls below to promote. |
| Bilingual quality | The gateway bundle schedules a probe every 30 minutes. Provide an enrolled credential in `inference-quality-credentials` and allow at least 24 synthetic requests per cycle. Archive the JSON output in the approved logging system. For the release workflow, allow for 24 baseline and 24 post-promotion requests in the same rolling quota. |
| Application integration | Run `python -m rehearsal.production_checks nawa` against the deployed NAWA HTTPS origin, with `--path`, an approved synthetic cases file and `NAWA_CHECK_TOKEN`. Each case has `id`, `language`, `document` and `expected`. The adapter must return `result`, `inference_request_id` and `model_revision`. For correlated evidence also supply `--gateway-origin` and an independent `LOCAL_RELEASE_TOKEN`. The check then requires the same request ID and serving revision in a completed gateway telemetry record. |
| GPU benchmark and recovery | Run the [GPU rehearsal](GPU-REHEARSAL.md) and [production-readiness workflow](PRODUCTION-READINESS.md). Use `python -m rehearsal.production_checks recovery` during an authorized failure drill. Record the scope of the fault, observed interruption, and recovery time. For a no-interruption gateway failover, archive request continuity and pod replacement data separately. |
| Backup | Use `python -m rehearsal.shared_recovery --source-service SOURCE --restore-service DISPOSABLE_TARGET --destination /approved-backups/snapshot.dump`. Configure the private libpq service file via `PGSERVICEFILE`. Install PostgreSQL client tools matching the server version. Supply an empty isolated restore target, schedule snapshots with your approved backup system, and retain the checksum on encrypted off-host storage. |
| Audit and identity | Rehearse role separation, credential rotation, restricted egress and paging with staging credentials. Use `python -m rehearsal.audit_export --origin "$PRIVATE_GATEWAY_ORIGIN" --after GENERATION` to export contiguous pages. Write to an independent append-only destination and advance the cursor only after durable storage acknowledges the write. |
| Cost | Use `python -m rehearsal.production_checks cost --billing billing.json --budget AMOUNT` for a matched invoice window. The export contains `currency`, `window_start`, `window_end` and `workloads` with `name`, `actual_charge` and `successful_requests`. The optional renderer flags `--budget` and `--billing-pvc` add a scheduled budget job reading `/billing/billing.json`. Feed the PVC from your approved billing export. With `--evidence-deployment`, the job also publishes the report using `LOCAL_RELEASE_TOKEN` from `inference-budget-config`. Configure `GPUOPS_BILLING_PVC`, `GPUOPS_COST_BUDGET`, and optionally `GPUOPS_EVIDENCE_DEPLOYMENT` on the workflow environment. Route job failures through paging. |

Enable scheduled audit export with `--audit-pvc` or the workflow's `GPUOPS_AUDIT_PVC` variable. The job authenticates using `LOCAL_RELEASE_TOKEN` from `inference-audit-credentials` and writes contiguous, checksummed batches to a separately managed PVC. Use a destination that supports locking, hard links and durable writes. Replicate exported batches to the approved immutable retention store and verify independent access and recovery during staging.

Archive approved staging results under **Production readiness** in the Operations Console. The cloud resources, registry, IdP, application adapter, billing export, and external integrations belong to the approved staging environment.
