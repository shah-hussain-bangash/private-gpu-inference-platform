# Inference API, resource controls and local acceptance

The standard text-chat API supports JSON completions, streamed chat chunks, model discovery, exact upstream token usage when supplied, and explicit finish reasons. Existing `local-test` callers keep their fixture response format. Send `X-Inference-Protocol: openai` to use standard responses with that legacy alias. Every other configured public alias uses standard responses automatically. A named single-model gateway also accepts `local-test` as a compatibility alias for existing evidence collectors; enrollment, model permissions, context and token policies use the configured canonical model. The multi-model root requires an explicit catalog alias. Pass `--model ALIAS` to `rehearsal.evaluate` when evaluating at that root.

This is a bounded text-chat subset: user/system/assistant messages, `max_tokens` or `max_completion_tokens` (1–128), `temperature` (0–2), `top_p`, `stream`, and `stream_options.include_usage`. Tools, multimodal content, embeddings, Responses API and arbitrary generation options are not implemented. Unsupported fields fail validation. No successful terminal marker is emitted for a failed or interrupted stream. Clients must treat a stream error or missing terminal marker as an incomplete response.

## Configure one model

Add the following fields to the existing platform configuration, then review and sign the complete catalog as described in [enterprise staging](ENTERPRISE-STAGING.md). The numbers below are examples, not measured capacity limits.

```json
{
  "public_model": "documents",
  "context_window_tokens": 1024,
  "max_output_tokens": 64,
  "separate_operator_roles": true,
  "independent_promotion": true
}
```

`context_window_tokens` must match the actual model runtime context. The gateway calls the selected revision's `/tokenize` with the complete chat messages and generation prompt. It rejects prompt plus reserved output exceeding the configured context before generation. Tokenizer failure rejects admission. Readiness requires both `/health` and the exact configured served model in `/v1/models`; promotion additionally uses the existing bilingual validation and readiness gates. The fixture server exposes explicitly synthetic model aliases for protocol rehearsals.

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8000/v1", api_key=issued_workload_token)
response = client.chat.completions.create(
    model="documents",
    messages=[{"role": "user", "content": "Return the supported procurement reference."}],
    max_tokens=32,
)
print(response.choices[0].message.content)
```

Use private HTTPS outside loopback. `GET /v1/models` lists only models allowed to the enrolled workload; `GET /v1/models/{id}` returns one allowed model. The official Python SDK is exercised by the engineering workflow as a verification dependency, not a runtime dependency.

## Token budgets and model permissions

Optional workload fields:

```json
{
  "name": "document-service",
  "subject": "exact-issued-workload-subject",
  "max_inflight": 2,
  "requests_per_minute": 60,
  "max_output_tokens": 64,
  "allowed_models": ["documents"],
  "tokens_per_minute": 6000,
  "tokens_per_day": 100000
}
```

An omitted model list permits configured models; an empty list permits none. Token budgets are rolling 60-second and 24-hour windows. Admission reserves tokenizer-counted prompt tokens plus the requested output maximum. A completed upstream response settles the reservation to its validated actual usage. Missing usage, cancellation, process loss and generation failure retain the reservation for its window. Unknown usage is reported as unavailable, never estimated as actual usage. An upstream reporting more tokens than reserved is charged at that actual amount, and subsequent admissions are rejected as needed.

SQLite mode is one process: local quota windows reset on restart. Shared PostgreSQL reservations survive gateway restart and serialize admissions across replicas. Start a rolling upgrade with token policies disabled until all replicas run this version; older replicas cannot enforce the new reservation rules. Token budgets bound consumption, while matched billing evidence remains necessary for monetary cost attribution.

## Separate operator permissions

With `separate_operator_roles: true`, set distinct IdP scopes through the existing secret configuration:

| Variable | Permission |
| --- | --- |
| `PLATFORM_OPERATIONS_SCOPE` | Read operations, release status and history |
| `PLATFORM_VALIDATE_SCOPE` | Validate a candidate |
| `PLATFORM_PROMOTE_SCOPE` | Promote, roll back, start or stop a canary |
| `PLATFORM_RELEASE_SCOPE` | Existing operations mutations: acknowledge incidents, run benchmarks, import evidence |
| `PLATFORM_METRICS_SCOPE` | Dedicated monitoring identity when `metrics_reader_only` is enabled |

Assign multiple scopes where an operator needs multiple permissions. `independent_promotion` requires the promoter's verified subject to differ from the successful validator, including when starting a canary. Existing approvals without a recorded validator cannot pass that policy. Rollback remains available to a promoter without requiring a second person during recovery. Policies are included in the validation fingerprint.

The browser sign-in flow continues to require its existing release scope. Use scoped bearer credentials for API-only reader/validator/promoter roles. UI actions remain protected by server permissions.

## Multiple independent models

`platform_local.multi_model:create_multimodel_app` exposes one inference origin backed by separate managed deployments. Each model has its own signed platform configuration, revision catalog, bilingual release policy, quota store, audit history and state database. Stable and candidate capacity must be provisioned separately for each model. Cross-model workload budgets must be enforced by the caller or a shared external budget system; these policies are deployment-scoped.

Set `PLATFORM_MODEL_CATALOG` to a file shaped like:

```json
{
  "models": [
    {"model": "documents", "config": "documents.platform.json", "state_db": "state/documents.sqlite"},
    {"model": "assistant", "config": "assistant.platform.json", "state_db": "state/assistant.sqlite"}
  ]
}
```

Paths are relative to that file. Create the state parent directories first. Each configuration's `public_model` must match the catalog alias. For PostgreSQL, specify a distinct `postgres_dsn_env` variable for each model; each must identify a separate logical database. For signed catalogs, specify `signature_env` per model and retain the independently supplied `PLATFORM_CATALOG_PUBLIC_KEY`. Existing identity and upstream credential environment settings apply to all models. No credentials are changed by this factory.

Start on loopback with:

```bash
python -m uvicorn platform_local.multi_model:create_multimodel_app --factory --host 127.0.0.1 --port 8000
```

Root `/v1/chat/completions` dispatches by model without buffering the generated stream. Root `/v1/models` aggregates only authorized catalogs. Per-model management APIs and metrics are under `/models/{alias}/internal/…`. Use these prefixed APIs or each model's bearer-authenticated console at `/models/{alias}/operations/` for management. Its header selector switches authorized model workspaces. Organization sign-in callbacks still require a single-model origin. Root readiness requires every configured model deployment to be ready. The dispatcher limits request size and body-read time before handing off to the authenticated child gateway.

## Cumulative monitoring

The managed scrape endpoint adds `gpuops_requests_total`, `gpuops_tokens_total`, `gpuops_usage_unavailable_total`, and duration/first-delta histograms in milliseconds. They persist in the model's state database and update in the same transaction as the deduplicated observation. Histograms include failed and rejected authorized, valid requests; first-delta samples exist only when text was observed. Prometheus can calculate rates and aggregate latency distributions across replicas. Authentication and malformed-request failures remain outside this serving denominator.

Counters begin at schema migration 4; historical rolling observations are not backfilled. A restore can reset counters to its snapshot. When replicas share a database, the scrape value is deployment-wide: scrape one elected endpoint or deduplicate replicas before aggregating. Do not sum the same shared series across replicas. Existing rolling gauges remain available with their original meaning. Standalone gateways keep a process-local `app.state.service_metrics` collector.

Continue scraping vLLM's native waiting/running request and generation metrics for queueing and generation throughput, and DCGM for device metrics. Gateway first-delta latency includes scheduling and transport; it is not a GPU-only measurement.

## Repeat local acceptance

Run on Linux/WSL with the locked requirements installed:

```bash
python -m unittest discover -s tests -v
python -m rehearsal.local_acceptance > local-acceptance.json
```

The local acceptance command starts only disposable loopback processes. It validates the deterministic English/Arabic fixture release, rejects an Arabic citation regression, promotes a passing fixture, restarts the gateway, rolls back, observes a stopped/restarted synthetic upstream, and checks structured citation review fallback. The report labels synthetic provenance, the Git revision and a digest of actual checkout bytes. It never treats fixture matches as model-quality or production-availability evidence.

For fresh **real-model** results, separately start the pinned local vLLM model from [GPU rehearsal](GPU-REHEARSAL.md). Use the existing evaluator, session collector and recovery observer with synthetic documents and the already configured local workload credential. Do not stop another service; a real-model recovery drill requires a disposable serving process owned by that rehearsal. Keep fresh reports separate from the historical [RTX 3080 archive](RTX3080-WORKSTATION-REHEARSAL.md). Citation checks require independently reviewed facts from the current request's authorized sources. Unverified or conflicting results stay in human review; passing the deterministic resolver does not establish extraction quality.

## Next step: private staging acceptance remains pending

No staging environment is created by these changes. Before running the existing [production readiness workflow](PRODUCTION-READINESS.md), provide:

- A private HTTPS gateway and Kubernetes API reachable from an approved runner, with namespace-scoped access and the reviewed Git revision.
- Independent stable/candidate GPU capacity, digest-pinned runtime images, read-only verified model artifacts, TLS identities and restricted service paths.
- A TLS-verified PostgreSQL database per model, least-privilege roles, an isolated restore target, encrypted backups and independent audit retention.
- Organization-issued workload, operations, validation, promotion and metrics scopes; supply existing credentials through the secret mechanism without publishing them.
- A protected metrics collector, GPU exporter, trace collector and tested on-call receiver.
- An application adapter returning the inference request ID and serving revision, independently reviewed source facts, and a fresh blinded bilingual corpus with agreed per-language and task thresholds.
- Agreed recovery objectives and approved fault procedures for gateway loss, GPU worker loss, zone loss and database failover, plus continuity and data-loss measurements.
- Matched attributable billing evidence and application/platform/operations sign-off.

Record each result as fixture, synthetic real-model, or staging deployment evidence. No local synthetic run can complete live staging acceptance or overturn a failed real-model quality gate.
