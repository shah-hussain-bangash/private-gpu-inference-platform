# Worker declaration consistency

The subsequent [offline manifest producer and catalog/profile bridge](OFFLINE-WORKER-MANIFEST.md) now generates reproducible declarations from staged artifact checks and enforces configured request settings. Live manifest issuance tied to an actual loaded worker remains pending; the original evidence below retains its earlier revision/scope.

The vLLM adapter previously checked `/health` and `/v1/models` for the configured alias. Two different workers can advertise the same alias. The new optional pin requires exactly one `X-Worker-Identity: sha256:<64 lowercase hex>` response header, with an exact value, on health, model catalog, tokenization and generation responses. Generation checks its own response before reading/yielding answer bytes; an earlier passing readiness check cannot authorize a different declaration later.

This is **self-reported consistency**, not authenticated loaded-weight/runtime/prompt attestation. A worker or proxy that falsely repeats the expected pin still passes. No raw vLLM endpoint currently implements a verified manifest producer in this project. Actual loaded artifacts, generation profile, prompt application and live intended-deployment acceptance remain pending.

## Configuration and behavior

In a later authorized managed catalog, add `worker_identity` mapping each protected revision name to its operator-reviewed worker manifest digest. For example, the shape is `{"worker_identity":{"candidate":"sha256:<actual reviewed digest>"}}`; the placeholder is deliberately invalid. Do not copy fixture pins into a live catalog. Require pins for every revision that must be protected, including initial/active/rollback targets; omitted revisions retain their existing checks. There is no automatic activation or mutation of existing settings.

The operator's manifest should bind verified model/tokenizer artifacts, runtime/image, prompt/template and supported generation profile. Canonicalization, issuance and verification of that manifest against the actual loaded worker are prerequisites for real acceptance, not implemented by this header consumer. Use the existing signed catalog and restricted operator configuration to protect the expected pin. Deploy through approved HTTPS/TLS trust (HTTP is allowed only for loopback). Existing upstream authorization stays unchanged; the expected pin is not sent as a request header or secret.

Pins form part of the release policy fingerprint when configured. Changing a pin invalidates old candidate approval on attempted use under the new policy, through the existing audited revocation path. Catalog revision fingerprints remain compatible; an empty mapping adds nothing to the prior policy. Each pinned revision must have its own standard vLLM HTTP backend; a custom or shared injected backend is refused before release database initialization.

Missing, unequal, duplicate or combined identity response values fail closed. Readiness returns false; tokenization/generation raise a sanitized failure and release no answer bytes from that response. Matching identity still requires the configured model alias and normal tokenizer/SSE/usage checks. This does not automatically roll back the active revision, prove service recovery or persist a worker-attestation event. Existing evidence checks and audit-write failure limitations still apply. A midstream worker change after response headers, dishonest proxy or forged declaration is outside this check.

## Observed local evidence — 14 December 2026

[Aggregate and preserved inputs](../evidence/worker-identity-consistency-2026-12-14.json) pins the executed source/test bytes and historical artifacts. All outputs here are synthetic, with no GPU/model startup or final held-out inference.

- Final focused suite: **14 tests / 1.834 s / zero skips**, WSL Python 3.14.4. Earlier development stages passed 11/0.460 s and 13/1.768 s; these are not additional independent acceptance samples.
- Related adapter, frozen-admission and release-evidence regressions: **39 tests / 52.849 s / zero skips**. Required lint and operations-state type checks passed.
- One owned ephemeral loopback HTTP server: matching health/catalog and generation succeeded, then a changed generation header was rejected before answer delivery. Its server/thread were closed and joined. This is actual local TCP with synthetic responses, not a real vLLM worker or serving-load/recovery measurement.
- Mock responses cover missing/wrong/duplicate/combined headers, model-name mismatch, tokenization, readiness-to-generation drift, exact Arabic fixture output/usage, sanitized gateway failure and unchanged opt-out behavior. Arabic literal preservation is not language quality.
- A new private temporary SQLite database reopened across pin changes without changing revision identity. A directly inserted **protocol approval fixture**, not quality approval, was revoked on promotion under a changed pin: HTTP 409, stable active, generation 1 to 2, approval cleared, zero worker HTTP calls.

These durations are test execution time, not request latency or recovery RTO. No new throughput, latency percentiles, GPU memory, quality scores, staging acceptance or cost measurements were obtained. Remote revision, merge checkout and CI results are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) after publication.

## Reproduce

Use the existing locked application environment and an isolated test workspace:

```bash
python -m unittest discover -s tests -p test_worker_identity.py -v
python -m unittest discover -s tests -p test_vllm_backend.py -v
python -m unittest discover -s tests -p test_frozen_admission.py -v
python -m unittest discover -s tests -p test_release_evidence.py -v
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

The TCP test listens only on a newly allocated loopback port; tests create their own temporary databases. No existing worker/dashboard/database is adopted. Frozen criteria, corpus, review, prompts and original services/settings remain unchanged. Overall release remains blocked pending independent review and authorized final-run resumption, feasible contained startup, a complete comparable real-model suite, verified serving identity/profile, real-model rollout/recovery, real application review and private staging.
