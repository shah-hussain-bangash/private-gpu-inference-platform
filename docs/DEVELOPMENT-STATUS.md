# Current development status and acceptance backlog

Latest release-control milestone: [durable primary replay checks](DURABLE-EVIDENCE-CHECKS.md). The default restart/dual-revocation-write defect is reproduced before and blocked after the change; real-model, independently reviewed quality, recovery and staging acceptance stay open. [Backup portability](BACKUP-PUBLICATION-PORTABILITY.md) now verifies functional Windows snapshots and separate hashing; Windows directory persistence, ACL acceptance and native symlink capability remain open.

Inspected starting source: `551c77ca5af2a069fdb2ed308f33d8e2eacfb5a7`, branch `quality/bilingual-evidence`, draft [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Remote main remains `a6f175441ddb88dfa6e347464268d6a886499188`. Open PRs #3/#4/#12 retain the same historical heads recorded in the [capability matrix](CANDIDATE-CAPABILITY-MATRIX.md); #12's failed procurement prompt is not selected. No branches were merged or overwritten.

Parent CI passed all three workflows (1,120 tests each; 4/4/7 skips); [exact parent source/merge/results](../evidence/durable-replay-intent-ci-50785377635.json). Current publication results belong to PR #19, rather than those historical counts. Overall release is blocked. An empty GitHub review timeline does not exclude review elsewhere, but the actual review manifest remains pending 0/30.

## Capability classification

| Capability | Classification and evidence | Remaining acceptance |
| --- | --- | --- |
| Authentication, policy, admission and bounded generation | Implemented and verified with software/disposable fixtures; [architecture](ARCHITECTURE.md), [security](../SECURITY.md) | Intended private identity/network and tenant isolation |
| Streaming, cancellation, usage and slot cleanup | Implemented and verified with synthetic protocol tests; latest [stalled-delivery fix](STREAM-DELIVERY-DEADLINE.md) | Real-worker compatibility and sustained client/network conditions |
| Real-model vLLM serving | Implemented; historical RTX 3080 observations only; [workstation repeat](WORKSTATION-REPEAT-2026-12-11.md) | Current fit/readiness unverified after OOM and interruption |
| External supervision/descendant containment | Implemented CPU foundations; many failure paths simulated; [bounded proposal](BOUNDED-STARTUP-EXPERIMENT.md) | Blocked on delegated Linux scope; actual kernel/model acceptance absent |
| Bilingual evaluator and frozen policy | Implemented and verified offline; historical exposed-case results include unsafe Arabic abstention regression | Blocked on actual independent review and explicit final-run resumption |
| Frozen release/rollback controls | Implemented fixture controls and opt-in admission; [release binding](RELEASE-EVIDENCE-BINDING.md) | [Primary replay intent](DURABLE-EVIDENCE-CHECKS.md) closes the tested restart gap; loaded identity, mixed-version rollout and intended deployment remain unaccepted |
| NAWA adapter/document journey | Implemented and contract-tested with synthetic documents; [journey](SYNTHETIC-DOCUMENT-JOURNEY.md) | Real authorized sources/IAM, representative questions and human acceptance |
| Metrics, correlation, dashboards and incident/recovery tools | Implemented with fixture/browser checks and separate historical GPU evidence; [operations](OPERATIONS.md) | Live alerts/operator acknowledgement and intended-load SLOs |
| Ingress/off-host/full-service recovery | Missing accepted end-to-end evidence; process/database fixtures are separate | Existing private environment, isolated targets and named operators |
| Attributable cost advantage | Missing measurement, no savings claim | Matched quality/workload/window and approved attributable receipts |

“Verified” in this table always has its stated test scope; it does not mean production acceptance. Independent human labels, real model observations and simulation are separate evidence classes.

## Operating journey and ownership

Client requests enter the serving API with an authenticated identity, authorized model/task and opaque request ID. Gateway policy bounds body/context/output and rejects excess work; it does not create an unbounded queue. The vLLM adapter handles the operator-configured worker origin, TLS/declaration checks and one text completion stream. Cancellation/deadline cleanup releases owned gateway resources; upstream closure is not remote execution-abort proof.

Metadata-only telemetry joins request/revision/outcome/timing without default prompt/document logging. The separate evaluator produces source/data/prompt/runtime-bound evidence. Administrative roles control validation/promotion/rollback, separate from inference authorization. A successful software run cannot approve frozen quality or production traffic. Incident handling preserves the failure and chooses the appropriate worker/gateway/database/environment runbook. [Detailed trust boundaries](ARCHITECTURE.md), [API and privacy](../SECURITY.md), [release gates](ACCEPTANCE-HANDOFF.md).

## Serving engine decision

Retain the existing vLLM adapter and pinned AWQ baseline for comparable future work; do not start it until feasibility and supervision prerequisites pass. The [v0.34.0 quantization documentation](https://docs.vllm.ai/en/v0.34.0/features/quantization/) lists AWQ/Ampere support, but kernel compatibility does not establish current 10-GiB fit, driver/runtime compatibility or model-license permission.

The [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) offers a CPU/GPU server with GGUF model loading. Adopting it here would require independently pinned artifacts/runtime, contract checks and a separately identified quality/resource comparison. It is an alternative for investigation, not evidence that this frozen AWQ setup fits or performs better. No second engine, model download, conversion, driver/runtime change or license assumption is introduced. Reverify the cached model/tokenizer bytes, exact model license/use rights and runtime before any approved startup.

## Prioritized backlog and acceptance criteria

| Priority | Deliverable | Acceptance criterion / dependency |
| --- | --- | --- |
| P0, completed software milestone | [Require boolean-true basic readiness](READINESS-PROBE-FAILURES.md#basic-gateway-readiness--21-december-2026) | Five truthy malformed callback values return 503; six new controls and related tests pass; software CI only, no GPU acceptance |
| P0, completed software milestone | Bound stalled streaming delivery in every limiter mode | Two parent regressions fail; final five delivery controls and related tests pass; publish same-head CI. [Evidence](STREAM-DELIVERY-DEADLINE.md) |
| P0, environment blocked | CPU-only delegated containment trial | Operator-provided dedicated writable cgroup-v2 scope; one bounded fixed descendant scenario; direct wait, empty/removal receipts, durable final journal and claim clearance; uncertainty blocks overlap |
| P0, missing real-model integration | Reviewed model admission/readiness/supervision | After CPU acceptance: pinned artifacts/license, fresh external monitoring, justified budgets, owned descendants, unique endpoint and explicit abort/cleanup. One startup-only trial; no quality requests or automatic retry |
| P0, human blocked | Independent 30-pair review | Eligible reviewer, exact dataset hash/reference, equivalence/citations/abstentions/ambiguity and versioned corrections. Agent labels cannot approve it |
| P1, paused | Comparable final bilingual and bounded capacity runs | Explicit resumption plus review/startup prerequisites; frozen criteria, all request outcomes and complete source/runtime/hardware provenance; publish per-language/category/pair results and failures |
| P1, correctness acceptance open | Intended release enforcement and restart durability | Actual failing candidate blocked; changed evidence revokes approval; accepted identity persists as designed; rollback restores intended artifact. Default primary intents now pass the local reconstruction controls; verify compatible intended rollout and storage failure/restore semantics without treating fixtures as distributed durability |
| P1, environment/data blocked | Representative application and recovery acceptance | Authorized documents/source IAM, known-task contract, model provenance, no silent external fallback; separately measure worker, gateway, ingress, database and off-host recovery |
| P1, unresolved incident | Retained Kubernetes TCP failures | Reproduce only in an isolated approved environment, correlate failed request across network/server layers, retain losses/timeouts; green fixtures are not a diagnosis |
| P1, platform acceptance open | [Platform-specific backup durability](BACKUP-PUBLICATION-PORTABILITY.md) | Functional copy/file flush verified locally; require appropriate directory persistence, private ACL review and representative restore/power-loss evidence in the intended environment |
| P2, environment/budget blocked | Private staging, operational and cost sign-off | Existing HTTPS/identity/shared state, isolated restore target, named operators/alerts, agreed SLO/RTO/RPO, matched attributable cost evidence; no provisioning or savings assumption |

Independent serving correctness work can continue while review/environment prerequisites are pending. Additional tests must target an observed failure or a concrete acceptance gap; repeated green checks and decorative UI do not close these gates. [Existing staging/access checklist](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

Latest backup milestone: [cooperative copy budget](BACKUP-COPY-BUDGET.md) reproduces the parent SQLite lock wait and verifies timeout/cleanup without publishing a partial snapshot. Related native selection passes 64 tests with two capability skips; full-command I/O bounds, intended storage and staging acceptance remain open.

Latest recovery-tool milestone: [shared restore-copy budget](RESTORE-COPY-BUDGET.md) bounds both isolated SQLite copies and propagates collector timeout without a successful report. Native verification: 78 tests / two capability skips / no failures or errors. This closes a local retry-loop gap; intended recovery, model and human acceptance remain pending.

Latest recovery correctness milestone: [SQLite logical restore integrity](SQLITE-RESTORE-INTEGRITY.md) blocks changed approval, canary, audit values and revision fingerprints that previously passed structural checks. Native related selection: 85 tests, no failures/errors, two capability skips. Intended-state authenticity, representative recovery and all model/human/staging gates remain open.

Latest observer correctness milestone: [strict staging response contracts](STAGING-RESPONSE-CONTRACT.md) replace truthy/malformed success observations with typed, unambiguous JSON and request-correlation checks. Native verification: 92 tests, no failures/errors, two capability skips. This does not approve model quality, private identity, worker provenance or staging.

Latest intake correctness milestone: [consistent advisory staging evidence](STAGING-EVIDENCE-INTAKE.md) blocks legacy/contradictory logical restore receipts and validates evidence shapes/types. Native verification: 100 tests, no failures/errors, two capability skips. This changes newly compiled advisory checks, not existing stored reviews, gateway approvals or actual staging acceptance.

Current implementation source `5fec940` passes native 100-test and three 1,165-test unit selections, but [CPU switchback acceptance failed](KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md): post-restoration EN 11/12, AR 12/12 after a 5,003.9651 ms caller ConnectTimeout. Engineering/PostgreSQL workflows passed; CPU workflow and later promotion-traffic gate remain blocked. Evidence-only retention does not rerun unchanged code or repair the network cause.

Latest diagnostic scope: [early promotion failure capture](PROMOTION-ROUTE-FAILURE-CAPTURE.md) covers the three omitted route stages with four added POSIX shell controls. Native verification was unavailable during preparation; same-revision CI is recorded on PR #19. This instrumentation does not resolve the retained Kubernetes ConnectTimeout, approve held-out labels or close staging acceptance.
