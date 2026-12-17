# Explicit application task contract — 14 December 2026

The [separate synthetic document adapter](SYNTHETIC-DOCUMENT-JOURNEY.md) now exercises caller-owned source permissions, persisted gateway correlation, span checks and simulated review around this unchanged task API. It does not add durable task/document fields to the gateway database or accept task-prompt quality; its workflow database and acceptance states are separate.

`POST /v1/tasks/completions` implements application-selected **field extraction** and **answers with citations**. The verified application chooses the task and response language; the gateway does not infer them from English, Arabic or mixed-language text. This closes the caller-contract gap behind evaluator-selected task categories. It does **not** demonstrate inferred-router accuracy, model answer quality, citation fidelity or independent acceptance.

The frozen baseline/candidate prompts, thresholds, corpus and pending review are unchanged. These new task instructions are a separate, unaccepted application prompt contract. Successful responses carry `X-Task-Quality-Status: unaccepted`; existing release validation does not evaluate this new contract. Do not use its software checks to approve a model or a workplace deployment.

## Authorization and request behavior

- Existing inference authentication must succeed and bind a verified workload subject. Tasks default to denied: only a configured workload's `allowed_tasks` grants task access. Existing `allowed_models`, quotas, concurrency, context, output, timeout and release selection still apply. A request cannot grant itself a task, role, model permission, system prompt or generation temperature.
- `require_task_contract: true` also denies that workload's raw `/v1/chat/completions` path, including the legacy model alias and mounted multi-model paths. Without that flag, raw chat remains an authorized free-form capability; `allowed_tasks` alone does not restrict it. Existing workloads retain their earlier chat behavior and default budget fingerprints/overrides.
- Supported task names are `extract_fields` and `answer_with_citations`; task selection is exact and case-sensitive. Both require `response_language: en` or `ar`, a nonblank `question` and caller-authorized `source`. English, Arabic and mixed-language content are accepted without changing the selected task/language.
- Missing task/language/source, an unknown or combined task name, or excessive combined context returns a bounded JSON clarification before tokenizer, quota admission or inference. Guidance is supplied in English and Arabic with the workload's allowed task list. Invalid types, unexpected fields, non-finite JSON and duplicate keys are rejected. A list of multiple tasks is invalid. Structurally malformed requests return `400`; clarification is `422`; identity/permission failures are `401`/`403`.
- Field extraction asks for a JSON object containing requested fields, with `null` for absent/ambiguous values. Cited answering asks for source quotations plus `[source]`, or `UNKNOWN` when unsupported/ambiguous. These are **instructions**, not enforced output schemas, verified citations or measured abstention correctness. Model conformance needs a separate reviewed evaluation.
- The source/question become JSON-encoded user data under fixed system instructions; untrusted text cannot select a different server task. This is not proof that a model will resist prompt injection or detect every semantic conflict. If a caller selects extraction but asks for translation, the gateway preserves extraction; a trusted application must resolve that intent conflict before submission.

The request body remains limited to 16 KiB. Question/source field bounds are 2,048/4,096 characters; their combined encoded context must fit the existing 4,096-character message bound. Actual token context accounting includes the compiled system instructions and encoded user message. No truncation, document retrieval or source-permission lookup is performed.

## Configuration and synthetic example

Add task permissions only to the intended workload in its reviewed/signed catalog. Do not change existing private catalogs or credentials merely to run a demonstration. Example workload fragment:

```json
{
  "name": "document-review", "subject": "verified-application-subject",
  "max_inflight": 1, "requests_per_minute": 30, "max_output_tokens": 128,
  "allowed_models": ["documents"],
  "allowed_tasks": ["extract_fields", "answer_with_citations"],
  "require_task_contract": true
}
```

Synthetic request body, for a separately approved endpoint test:

```json
{
  "model": "documents", "task": "extract_fields", "response_language": "ar",
  "question": "استخرج الإجمالي والعملة.", "source": "الإجمالي: 20 درهماً إماراتياً.",
  "max_tokens": 64, "stream": false
}
```

JSON and SSE responses use the existing completion protocol. Retain `X-Request-ID`, `X-Model-Revision`, `X-Inference-Task`, `X-Response-Language`, `X-Task-Contract`, `X-Task-Contract-SHA256` and the unaccepted-quality header. These correlate the caller's receipt; this increment does not add durable document/task metadata to the operations database. Existing request/revision observations continue. An application must retain only approved, appropriately protected correlation records.

The contract digest binds the exact task module bytes, including schema/compiler/refusal behavior. Task-enabled managed release policies also bind this digest and workload task permissions/requirement; changes invalidate an old policy approval rather than silently reusing it. This is consistency evidence, not signed runtime attestation, independent approval or a new task-quality gate. Legacy task-disabled policy and budget fingerprints remain compatible.

## Checks and reproduction

```bash
python -m unittest discover -s tests -p test_task_contract.py -v
python -m unittest discover -s tests -p test_gateway.py -v
python -m unittest discover -s tests -p test_inference_capabilities.py -v
python -m unittest discover -s tests -p test_managed_release.py -v
python -m unittest discover -s tests -q
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
python -m mypy --follow-imports=silent --check-untyped-defs platform_local/operations_migrations.py platform_local/operations_store.py
```

The [machine-readable evidence](../evidence/known-task-contract-2026-12-14.json) records tests, exact source hashes, preservation and limitations. Eighteen synthetic tests cover 12 task/response-language/content combinations (two tasks × two response languages × English/Arabic/mixed inputs), auth/enrollment/task/model permissions, clarification, strict parsing, streaming, compiled-context accounting, quotas, raw-chat enforcement, multi-model mounts, mocked vLLM wire shape, release-policy identity and legacy budget override persistence. Outputs are fixtures: the tests make no language correctness, citation/abstention quality, safety or generalization score claim.

The initial 15-test run had one failure: the test expected revision `stable` instead of the existing local fixture's `local-stable`. The assertion was corrected; this was not a model-quality failure or a threshold change. The original full local suite passed 545 tests (two PostgreSQL skips) before a final cross-version decoder guard. The follow-up task suite passed 18/18 in 1.698 s: a simulated decoder recursion error returns a sanitized client error without inference. Two bounded native parser calls on this workstation returned ordinary validation errors; no actual recursion failure on this runtime is claimed. Remote full-suite results and tested revisions are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Open acceptance and next application work

A new independently reviewed English/Arabic task-quality dataset and prospective policy are needed before evaluating these instructions. Keep development examples separate; include missing/contradictory sources, citation spans, abstention and adversarial document instructions. Final frozen held-out inference remains pending at the owner's instruction and cannot be reused for this new contract. Model startup still requires the [delegated containment and admission prerequisites](BOUNDED-STARTUP-EXPERIMENT.md).

The next document-workflow deliverable must bind approved synthetic/de-identified document identity and permissions to application request, gateway request/revision/task-contract receipt, citation verification and human review. A task allowlist is not a document ACL. The [NAWA protocol](NAWA-PILOT-ACCEPTANCE.md) remains an unaccepted pilot; no private document upload, workplace integration or staging deployment occurred here. Overall release remains blocked; no new real-model serving, recovery or cost result is claimed.
