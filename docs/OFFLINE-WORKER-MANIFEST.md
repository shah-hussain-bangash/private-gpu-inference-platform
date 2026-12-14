# Offline worker manifest and generation profile

The [response-header pin consumer](WORKER-IDENTITY-CONSISTENCY.md) now has an offline producer and a strict managed-catalog bridge. The producer reuses the existing model-manifest scanner to verify staged configuration/weights/tokenizer bytes, hashes a UTF-8 prompt artifact, and records a digest-pinned runtime image and generation profile. It never loads model code, contacts a registry or starts a worker.

The result's explicit scope is `offline-artifact-verification`. **This is not live loaded-artifact attestation or bilingual quality acceptance.** Dummy fixture files exercise hashing, not valid model loading. The image reference is declared, not pulled/executed. A prompt hash does not prove that arbitrary chat messages use that prompt. No live header producer/proxy or model startup was added.

## Producer and consumer contract

`python -m rehearsal.worker_manifest` requires a staged directory, an existing model manifest, prompt, model alias and JSON generation profile. It checks every staged artifact against the supplied manifest, requires tokenizer configuration plus tokenizer.json/tokenizer.model, bounds metadata/prompt reads, rejects duplicate/nonfinite JSON and rechecks the model manifest after scanning. It outputs canonical compact JSON on stdout and the verified offline identity on stderr; failures exit 2 with empty stdout and a sanitized message. No output file is overwritten by the tool itself.

The schema binds raw model-manifest SHA-256 (including its formatting), runtime image, prompt SHA-256, alias and profile. Worker identity is SHA-256 of the strict parsed model's sorted compact Python JSON serialization; profile numbers normalize through the typed schema. Manifest whitespace/key order may differ without changing identity. This is a versioned project serialization, not a signature or a general RFC canonicalization claim.

In a later authorized managed catalog, retain `worker_identity` and optionally add `worker_manifests` with each revision mapped to `{"path":"<absolute private manifest file>"}`. A manifest requires an identity pin. Its file must be outside the source checkout, at most 64 KiB, parse strictly and match the configured canonical identity. Paths are not included in approval/policy receipts. No actual catalog, environment, key or credential was changed here.

Before backend/database construction the gateway checks alias, raw model-manifest digest against `model_digest`, image suffix against `runtime_digest`, exact configured context window and an output limit no larger than the profile. Manifest mode adds a policy binding, so pin-only approval cannot silently become manifest/profile approval. The existing signed catalog protects intended pins; artifact authenticity and the actual worker remain separate checks. Legacy and pin-only operation remain available; cover every active/candidate/rollback revision that requires this mode.

For a manifest-bound vLLM backend, both tokenization and generation refuse requests whose output cap, temperature or top_p conflict with the profile **before sending HTTP**. Generation serializes the profile's fixed seed. Existing gateway token-count/context bounds and per-response identity checks still apply. The output setting is a cap, so shorter requests may be allowed; this does not establish equivalence to the exact frozen evaluation workload. Prompt metadata does not apply templates or accept task quality. Refusal follows existing sanitized backend/tokenizer failure handling, not an automatic retry or active rollback.

The manifest/profile is captured at gateway construction. Editing its file later does not update the captured policy or backend; replace/restart through the approved process with fresh applicable quality evidence. Scanning trusted files is not an atomic filesystem lease: concurrent/post-scan artifact changes and a worker or proxy falsely echoing the pin are outside this check. Actual honest manifest issuance tied to loaded artifacts/runtime/template/profile is still required.

## Observed checks — 14 December 2026

[Executed-source and preservation ledger](../evidence/offline-worker-manifest-2026-12-14.json): **67 tests passed in 61.157 s, no skips**, WSL Python 3.14.4. This combined suite includes 14 new manifest tests, 14 identity checks, 6 adapter tests, 17 frozen-admission tests and 16 release-evidence tests. The initial 14-test development run passed in 1.793 s before adding CLI identity output; the final combined run covers that addition. Required lint and operations-state type checks passed.

The CLI exercised actual temporary files and subprocesses: unchanged fixture artifacts exit 0 with a reproducible identity; changed weights exit 2 with empty stdout. New HTTP mocks check matching generation/seed, refusal before any HTTP for out-of-profile requests, and manifest/catalog mismatch before database/backend creation. Existing identity regression covers real ephemeral loopback TCP with synthetic responses. No new real-model quality, throughput, latency percentile, GPU-memory or recovery measurement was obtained; test duration is not an RTO.

The ledger records raw executed-source hashes and published LF-normalized hashes separately. The unchanged existing model scanner has CRLF locally and an LF Git blob; the initial raw-byte comparison refused that mismatch. The explicit normalization check verifies their relationship without changing executed code or rerunning tests.

All **98 prior evidence artifacts** and seven protected inputs match parent bytes. The [previous milestone's CI aggregate](../evidence/worker-identity-ci-49273092888.json) is now retained with its original d635ef2 head, 53ec1aa merge and workflow identities; this is retention, not a new execution. Latest remote checks and exact published/tested revisions are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Reproduce without model startup

Use the existing locked application environment and an isolated staging copy. Keep prompts and actual artifact manifests private. Supply a separately reviewed runtime image/model manifest; the producer verifies staged content, not the review's authenticity. Example commands use operator-supplied paths and do not fetch models:

```bash
python -m rehearsal.worker_manifest /private/staged-model \
  --model-manifest /private/model-manifest.json \
  --prompt /private/prompt.txt --served-model approved-worker \
  --generation-profile /private/generation-profile.json
python -m unittest discover -s tests -p test_worker_manifest.py -v
python -m unittest discover -s tests -p test_worker_identity.py -v
python -m unittest discover -s tests -p test_frozen_admission.py -v
python -m unittest discover -s tests -p test_release_evidence.py -v
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

Generation JSON fields are context_window_tokens, max_output_tokens, temperature, top_p and seed. Set actual approved values rather than fixture defaults; changing model/profile/prompt requires its own evaluation identity. Preserve the frozen candidate, thresholds, corpus and pending review. Overall release remains blocked: independent labels and authorized final-run resumption, feasible owned startup/containment, complete real comparison, loaded worker identity/profile and actual canary/rollback/recovery, application human review and private staging remain open.
