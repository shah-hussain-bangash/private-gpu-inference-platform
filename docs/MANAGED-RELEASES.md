# Durable model releases

The managed gateway adds persistent release state to the existing inference API. It serves one active revision at a time. An inactive, already-running model revision receives a frozen Arabic and English evaluation before it can be promoted. After promotion, the previous revision stays eligible for immediate rollback while its backend remains available. An admitted stream keeps the revision it selected. Keep both processes running until old streams finish. Killing a serving process can interrupt streams.

## Run the complete workflow on CPU

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m rehearsal.managed_loopback
```

Run the loopback command on Linux or macOS. It starts three deterministic upstream processes and a gateway on ephemeral loopback ports. It rejects a ready candidate that misses an Arabic citation, validates a second candidate, promotes it, restarts the gateway, and rolls back. It verifies streamed and non-streamed inference, separate credential roles, stale generation rejection, and persisted audit events. The JSON output identifies the protocol fixtures and contains no credentials or model answers. GitHub Actions runs the same command.

## Serve two real GPU revisions on one approved host

Use Linux with Docker Compose, NVIDIA Container Toolkit, two allocated GPUs capable of running the chosen models, and two pre-staged read-only model directories. For a one-GPU sequential rehearsal use the [existing GPU guide](GPU-REHEARSAL.md). The two-GPU layout keeps both revisions available during a release.

1. Build the gateway from the repository with the existing container recipe. Set `PYTHON_BASE` to an approved digest-pinned Python base. Tag and push the built image to your approved registry. Use the resulting digest reference for `GATEWAY_IMAGE`.
2. Copy `deploy/managed-gpu.example.json` to a restricted working directory. Set the deployed Git SHA and the approved quality thresholds independently for English and Arabic. Replace each model digest with the SHA-256 of the verified model artifact manifest, and each runtime digest with the digest of the configured vLLM image. The deployment operator verifies those identities against the actual serving processes.
3. Supply these environment variables through an approved secret or configuration mechanism. The revision catalog JSON holds configuration, while credentials come from the environment.

| Variables | Values |
| --- | --- |
| `PLATFORM_CONFIG_FILE` | Absolute path to the completed gateway JSON |
| `GATEWAY_IMAGE`, `STABLE_VLLM_IMAGE`, `CANDIDATE_VLLM_IMAGE` | Approved image references including immutable digests |
| `STABLE_MODEL_DIRECTORY`, `CANDIDATE_MODEL_DIRECTORY` | Absolute paths to the two verified model directories |
| `STABLE_GPU_ID`, `CANDIDATE_GPU_ID` | Distinct device IDs available on the host |
| `LOCAL_GATEWAY_TOKEN`, `LOCAL_RELEASE_TOKEN` | Distinct disposable application and operator credentials |
| `STABLE_UPSTREAM_TOKEN`, `CANDIDATE_UPSTREAM_TOKEN` | Separate private credentials for the two upstream servers |

```bash
docker compose -f deploy/managed-gpu.compose.yml config --quiet
docker compose -f deploy/managed-gpu.compose.yml up -d
curl --fail http://127.0.0.1:8000/readyz
```

Allow time for the model to load before checking readiness. The only published port is the loopback gateway port. The named Docker volume retains SQLite release state across container restarts. Use `docker compose -f deploy/managed-gpu.compose.yml down` after exporting evidence. Preserve the named volume for a repeat session that should resume the same release state. Rebinding an existing revision name to different immutable metadata is rejected. Add a new revision name when the artifact, runtime, origin, or served model name changes.

## Control a release

Use the configured gateway origin and the authorized operator bearer token. Start with `GET /internal/releases` and use the returned generation in the next action. Send `{"revision":"candidate-v2"}` for validation and promotion. Use the recorded previous revision for rollback.

```bash
export PLATFORM_ORIGIN=http://127.0.0.1:8000
curl --fail-with-body "$PLATFORM_ORIGIN/internal/releases" \
  -H "Authorization: Bearer $LOCAL_RELEASE_TOKEN"

curl --fail-with-body "$PLATFORM_ORIGIN/internal/releases/validate" \
  -H "Authorization: Bearer $LOCAL_RELEASE_TOKEN" \
  -H "X-Release-Generation: 0" -H 'Content-Type: application/json' \
  -d '{"revision":"candidate-v2"}'

curl --fail-with-body "$PLATFORM_ORIGIN/internal/releases/promote" \
  -H "Authorization: Bearer $LOCAL_RELEASE_TOKEN" \
  -H "X-Release-Generation: 1" -H 'Content-Type: application/json' \
  -d '{"revision":"candidate-v2"}'

curl --fail-with-body "$PLATFORM_ORIGIN/internal/releases/rollback" \
  -H "Authorization: Bearer $LOCAL_RELEASE_TOKEN" \
  -H "X-Release-Generation: 2" -H 'Content-Type: application/json' \
  -d '{"revision":"stable-v1"}'

curl --fail-with-body "$PLATFORM_ORIGIN/internal/releases/history?after=0&limit=50" \
  -H "Authorization: Bearer $LOCAL_RELEASE_TOKEN"
```

The numbers above apply to a fresh database and successful validation. A failed evaluation returns HTTP 422, persists the result, clears any approval, and advances the generation. A stale generation or missing, stale, or incompatible approval returns 409. The approval binds the candidate's configured identity to the dataset digest, solver settings, code revision, and quality thresholds. It expires after the configured interval. Target readiness is checked at promotion and rollback. Backends remain fixed for a configured revision. Only a release operator can query the history or change the route.

```bash
curl --fail-with-body "$PLATFORM_ORIGIN/v1/chat/completions" \
  -H "Authorization: Bearer $LOCAL_GATEWAY_TOKEN" -H 'Content-Type: application/json' \
  -d '{"model":"local-test","messages":[{"role":"user","content":"أجب بكلمة موافق فقط دون علامات ترقيم."}],"stream":true}'
```

The gateway keeps the existing public alias and response contract. Read `X-Model-Revision` to identify the configured revision that served a successful request. Use the existing [session evidence tools](SESSION-EVIDENCE.md) to collect quality, load, GPU telemetry and observed cost.

## Deploy the managed gateway to staging

`deploy/managed-gateway.k8s.yml` packages one gateway pod, an internal Service, and a network policy. Use one Uvicorn worker with the SQLite store on a persistent filesystem that supports SQLite WAL and locking, and use a storage class that enforces single-pod mounting where available. Plan for gateway interruption during updates. Back up and restore the database with the SQLite backup API or take a consistent storage snapshot with the gateway stopped. Keep the Kubernetes manifest, versioned configuration, artifacts and backups under the organization's access and retention controls.

- Replace the gateway image placeholder with the approved digest. Create the `managed-inference-config` ConfigMap with a `platform.json` key. Use separate approved HTTPS vLLM endpoints with certificate-valid hostnames as the serving origins. Create the `managed-inference-state` claim with appropriate access and retention settings.
- Provide the `managed-inference-credentials` Secret through your secret manager. Configure `PLATFORM_INTROSPECTION_URL`, `PLATFORM_TOKEN_ISSUER`, `PLATFORM_TOKEN_AUDIENCE`, `PLATFORM_INTROSPECTION_CLIENT_ID`, `PLATFORM_INTROSPECTION_CLIENT_SECRET`, `PLATFORM_APP_SCOPE`, `PLATFORM_RELEASE_SCOPE`, and any upstream credential variables referenced in the revision catalog. The identity provider must return `active`, `iss`, `aud`, `scope` and `sub` from its authorized token introspection endpoint. Authentication fails closed when that endpoint is unavailable.
- Approve the gateway's storage and credential access. Provide a trusted TLS ingress or equivalent encrypted workload-to-gateway channel. Label the approved ingress/client pods and their namespaces to match the ingress policy. Add environment-specific egress rules for only DNS, approved model endpoints and the identity endpoint. The supplied policy starts with all egress denied.
- Apply with `kubectl -n YOUR_NAMESPACE apply -f deploy/managed-gateway.k8s.yml` after rendering the image and creating the required resources. Verify live endpoint reachability, authentication, release, recovery and load using synthetic data. The deployment needs approved upstream TLS endpoints, identity integration and storage before target-environment acceptance.

The audit history records successful state transitions and completed validations, including failed quality gates. It records actor, revision, generation, scores and times. Use a protected organizational audit sink if you need independent retention and audit of denied calls. Application metrics are process-local. The single-gateway deployment requires a different shared state and admission design to provide highly available multi-replica coordination.
