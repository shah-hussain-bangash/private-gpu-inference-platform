# Proposed bounded startup experiment

**Reviewable proposal, not an executed or authorized startup.** Current findings are [read-only point observations](../evidence/workstation-feasibility-points-2026-12-14.json). They show nominal GPU headroom but cannot establish fit, exclusive use, allocation success or a model-safe host budget. Cache OOM, WSL interruption cause and earlier cleanup uncertainty remain unresolved.

## Prerequisites and intervention boundary

- An operator supplies a new dedicated cgroup-v2 subtree, with memory/pids controllers enabled, correct common-ancestor migration permissions and a separate control leaf. The current process scope is not writable. No helper may change shared parent limits/controllers or move existing services.
- The [external Windows watchdog ↔ owned Linux helper](EXTERNAL-WATCHDOG-BRIDGE.md) is implemented for fixed CPU timer/descendant scenarios and has passed a native refusal-only preflight. The [session-changing descendant scenario](CPU-DESCENDANT-SCENARIO.md) is implemented and locally checked; verify actual delegated containment/abort for Phase A. This helper has no model mode; a separate reviewed model-specific integration is required before Phase B. Existing uncertain claims, missing/stale observation, failed persistence and unconfirmed ownership must continue to refuse execution.
- Review a workload-specific resource contract and reference. The candidate protection values below are hypotheses for an operational experiment, **not validated capacity or accepted production settings**. Current cached model/runtime identities must be reverified before any load.
- Name the operator, private outside-WSL evidence directory, exact candidate commit, claim path, abort owner and postflight checks. Existing dashboard/services and other projects remain unchanged. No reset, WSL restart, driver/pagefile change or existing-service termination is part of this proposal.

## Phase A: accept the containment boundary without a model

One 30-second maximum CPU trial in the new scope, with an explicit 128 MiB memory bound, zero swap and eight-task limit (threads count). A fixed fixture creates a child in a new session; verify inherited kernel membership, allow the direct parent to exit, then verify the scoped abort reaches the surviving owned child. Require the direct wait receipt, empty scope, removed scope, durable final record and cleared fixed claim. Exercise observer loss/staleness by stopping only the newly owned observer or withholding its heartbeat; do not create host-memory pressure or restart WSL. Any uncertain result ends the attempt and retains the claim. No model/GPU library or quality dataset is loaded.

## Phase B: one startup-only model attempt, conditional on A and budget approval

| Dimension | Proposed bound / evidence |
| --- | --- |
| Model identity | Cached Qwen2.5-3B-Instruct-AWQ `3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd`; verify model/config/tokenizer digests and pinned runtime bytes |
| Inference profile | AWQ/float16, context 1,024, one sequence, eager, GPU fraction 0.55, seed 0; no threshold/prompt/corpus change |
| Resource hypothesis | New experiment scope: 8 GiB memory, zero swap, `pids.max=32` tasks including threads. Review runtime thread requirements before use; a task-limit/OOM is a retained failed attempt under this contract, not proof the model cannot fit under every configuration or a reason to silently increase the bound |
| Host protection hypothesis | External Windows sampling every 1 s; hold/abort if commit headroom below 16 GiB, physical availability below 8 GiB, observer unconfirmed, journal invalid, or query-start age exceeds 2.5 s. Floors require reviewed justification; point snapshots do not validate them |
| Time | One startup window at most 90 s plus explicit handshake/cleanup budgets. OS call stalls remain possible and must produce an uncertain outcome rather than a successful receipt |
| Endpoint | New loopback worker identity/port tied to the owned attempt; readiness must identify that new worker rather than an existing endpoint |
| Requests | Readiness only. **Zero frozen held-out, quality, capacity or application requests** in this proposal; internal runtime warmup is recorded separately |
| Abort | Host/observer/bridge failure, owned child exit, resource-limit event, timeout, failed readiness, cancellation or changed existing-service health ends the one attempt; no automatic retry |
| Cleanup/postflight | Child wait, owned-scope empty/removal, observer/helper wait receipts and Windows journal finalization; separately record GPU/process and existing-service observations. Missing receipts retain uncertainty and block overlap |

Before a later attempt, publish sanitized aggregate results including failure categories and all missing receipts. Private logs, process identifiers, credentials and host-specific paths stay outside GitHub. Do not backfill old checkpoints. No smaller model, cache/fraction reduction or alternative runtime may be silently substituted; it would be a separately identified candidate/configuration and comparison.

Even a successful Phase B proves only bounded startup under that experimental contract. It does not pass bilingual quality, sustained capacity, ingress/database/off-host/full-service recovery, real-model release control, cost or private-staging acceptance. Independent labels and explicit final-run resumption remain required; the owner instruction keeping final held-out inference pending stays in force.
