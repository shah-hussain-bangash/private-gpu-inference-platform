# Acceptance handoff

Current software update: [durable primary replay intents](DURABLE-EVIDENCE-CHECKS.md) close the tested default reconstruction/dual-revocation-write gap by committing a hold before evidence reads. Earlier default-gap observations below remain historical evidence; optional fence/process scopes are preserved. Intended rollout, storage restore/power-loss, real-model and private-staging acceptance remain open.

[Current capability classification and acceptance backlog](DEVELOPMENT-STATUS.md) keeps environment/human dependencies separate from independent engineering. The [bounded stream-delivery fix](STREAM-DELIVERY-DEADLINE.md) is a software milestone only; final held-out inference, model startup and private staging stay pending.

## Software verification checkpoint — 16 December 2026

Source `15a5605a99dfdb29ab2bc520df9bd673590b1fb9`, tested merge `bb9aaf3453efd908d42eaaa95d4edbb4bb102ba8`: engineering, PostgreSQL and CPU CI passed 803 tests each, skips 4/4/7, coverage 77%. [Complete aggregate](../evidence/failure-path-audits-ci-49735454895.json) binds the actual reports and three separate audit steps. Its successful rehearsal does not demonstrate scheduling after an actual new failure. [Archived preceding failure](FAILED-REHEARSAL-AUDITS.md) remains blocked and unresolved. No independent/model/staging acceptance follows from these passes.

Historical worker restarts recorded correct post-outage answers but omitted baseline correctness; they cannot meet the newer criterion retrospectively. [Field inventory and limits](RECOVERY-CORRECTNESS.md). Model-quality results and the final held-out pause are unchanged.

[Upstream stream correctness](UPSTREAM-STREAM-CONTRACT.md) now has a comparable four-case pre-fix/post-fix protocol record: malformed streams no longer become completed answers. Earlier valid streaming deltas can remain visible before failure. This does not resume final inference or establish real-worker/model/staging acceptance.

[Optional process-owned approvals](PROCESS-OWNED-APPROVALS.md) now have fresh-process dual-write refusal evidence with matching policy/evidence identities. This requires new approval after reconstruction; it is not transparent canary resumption or a change to the default deployment. No held-out inference or live environment was resumed.

[Optional local evidence fencing](LOCAL-EVIDENCE-FENCE.md) now has primary-audit-failure and fresh-process evidence with matching policy identities. Both-write failure remains a demonstrated restart gap. This was not enabled on the running console and does not resume held-out inference or accept staging.

Latest executable identity work adds an [offline staged-artifact manifest and enforced request profile](OFFLINE-WORKER-MANIFEST.md). It does not attest live loaded state or resume the pending held-out run. Exact source/test/preservation evidence is linked there; remote CI lives in draft PR #19.

The [candidate capability matrix and prioritized gaps](CANDIDATE-CAPABILITY-MATRIX.md) reconcile main/PRs #3/#4/#12/#19 at exact revisions, retain PR #12's failed prompt experiment and distinguish current read-only capacity points from startup acceptance. No older branch was merged and the frozen candidate/quality inputs remain unchanged.

**Historical acceptance record checked on 14 December 2026: local portfolio demonstration; release blocked.** Independent label review/final inference remain pending at the owner's request, and no private staging environment is available. This handoff changes no label, threshold, candidate, credential or deployment. [Evidence map](EVIDENCE-INDEX.md) · [Detailed staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

<a id="current-verification-checkpoint"></a>

## Historical verification checkpoint

At source `08acaca1c165a4091b536d02f404afa4cbd72b35`, draft PR #19 is unmerged, its discussion/review timeline contains no entries, and the actual label-review manifest remains pending. An empty GitHub timeline is not proof that no review exists elsewhere; no independent-label approval has been recorded for this evaluation.

`python -m rehearsal.workstation_audit` was replayed without inference and returned expected exit **1**, `audit_status: verified`, `release_decision: block`, `heldout_review: pending`. It checks consistency of the retained successful December 11 bundle, including the exposed challenge; it does not represent a new GPU run or replace the separate failed-startup decision below. Its checksum/replay success cannot establish independent authenticity or acceptance.

| Verified software/fixture evidence | Result and boundary |
| --- | --- |
| SQLite rollback audit-write fault | Wrong target refused; failed audit insertion preserves state/history across reopen; retry restores intended revision and stale retry is refused. [Scenario and command](ROLLBACK-AUDIT-ATOMICITY.md). In-process disposable SQLite evidence, not database/service recovery. |
| PostgreSQL rollback audit-write fault | Dedicated December 12 CI command passed 2/2 tests without skips on PostgreSQL 16.16 over TLS. Real adapter error `SharedStateUnavailable` / SQLSTATE `P0001`; new connections observe unchanged state/history after fault, then one persisted rollback after retry. [Exact retained report, source hashes and offline replay](POSTGRES-ROLLBACK-AUDIT-FAULT.md#retained-observation--12-december-2026). Synthetic transaction evidence, not connection-loss, failover or real-model acceptance. |
| Latest completed publication CI at inspected source | [Engineering](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/49217848216), [enterprise](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/49217848208) and [CPU](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/49217848264) passed at merge checkout `324895a03319aaaf7f1380be3f527474efe17bf7`. Generic suites each ran 466 tests with dependency/dedicated-database skips; the separate PostgreSQL command passed 2/2 without skips. CI is software/fixture evidence, not independent quality or private-staging sign-off. |
| Intermittent Kubernetes connection failure | Earlier 85/86 request / 42/43 pair observation remains failed and retained despite later green fixture runs. [Failure and limits](KUBERNETES-CONNECTION-FAILURE-2026-12-12.md). TCP failure cause remains unresolved. |

The next **quality acceptance** step remains independent review of the existing held-out labels. Final inference additionally requires explicit authorization to resume, viable GPU capacity/ownership supervision and complete provenance. Existing PostgreSQL fixture success does not close those dependencies. Local documentation, static checks and additional synthetic controls cannot substitute for this evidence; do not start another model run or add interface features to imply progress through these gates.

## Recorded release decision

The latest startup diagnostic at `bf1ec59` was [interrupted during a WSL restart](WORKSTATION-INTERRUPTION-2026-12-11.md), with unconfirmed cause and no final report/wait receipt. The CPU dashboard was manually restored from its existing checkout/database. Further GPU startup is pending workstation investigation; no new quality/load/recovery acceptance was obtained.

The earlier attempt at `9cb5699` failed with driver-reported OOM before readiness and still supplies the latest complete [retained strict decision](../evidence/workstation-attempt-02-decision-2026-12-11.json). The following table describes that historical decision, not current-head GPU acceptance. Separate checks and the later incomplete observation are not backfilled into its raw report.

| Compiler gate | Recorded result | Meaning |
| --- | --- | --- |
| `challenge` | Pending | No measurement ran in this attempt |
| `heldout` | Pending | Independent review and final inference not completed |
| `source_integrity` | Pass | Recorded measured source stayed unchanged |
| `label_review_capture` | Pending | Actual review remains pending |
| `baseline_prompt_identity` | Failed capture | Current rules match archive; required reference is outside the raw suite |
| `generation_observations` | Failed evidence | Required measured runs/observations absent |
| `baseline_artifacts` | Failed envelope | Separate cache-file checks matched; final-run fields absent |
| `inference_settings` | Pass | Recorded frozen settings/types match |
| `baseline_runtime_hardware` | Failed envelope | Separate metadata matched; required raw capture absent |
| `runtime_hardware_stability` | Failed envelope | Required before/after final-run captures absent |
| `execution_completed` | Failed | Startup failed before measurement |

Overall compiler result: **exit 1 / block**, with two passed recorded checks and nine non-passing/pending gates. [Startup failure, provenance and reproduction](WORKSTATION-STARTUP-FAILURE-2026-12-11.md). Query-only metadata and a later [successful 2 MiB create/release control](CUDA-GRANULE-DIAGNOSTIC-2026-12-11.md) do not establish model-cache capacity or repair that failure.

The last successful exposed challenge remains source `7c8e6c9`: baseline EN 8/9, AR 5/9; frozen candidate 9/9 each. Old-holdout Arabic stays 10/12 while required abstentions regress 2/2 → 1/2. These tuned synthetic results are historical regression evidence, not independent acceptance. [Paired errors and shortcut weaknesses](BILINGUAL-ERROR-ANALYSIS.md).

The [routing audit](BILINGUAL-ERROR-ANALYSIS.md#task-routing-cues-and-oracle-prefix-assumptions--12-december) shows that exposed task cues reproduce annotated prefix selection, while selected ambiguous fixtures defeat that cue rule. This is not a model rerun or causal ablation. Future application acceptance must document legitimate caller-selected tasks or separately review real request routing; do not retarget the frozen pending held-out evaluation.

The [canary restart guard](CANARY-RESTART-CONSISTENCY.md) now refuses missing persisted candidates without silently changing rollout state. Disposable software checks preserve generation, approval and audit history; real-model canary/rollback and service-recovery acceptance remain pending.

The [joint bilingual replay](BILINGUAL-ERROR-ANALYSIS.md#joint-englisharabic-correctness--12-december) additionally exposes a recovered citation/regressed abstention behind the old holdout's unchanged 10/12 jointly correct pairs. It reuses existing outputs and annotated pair IDs; independent translation review, final held-out inference and the frozen criteria remain unchanged.

The [runtime readiness fix](READINESS-PROBE-FAILURES.md) keeps unexpected/non-boolean probe results unready and preserves cancellation in disposable tests. It does not establish atomic admission, real-model canary/rollback or a service recovery time; the recorded release and staging dependencies remain open.

The [recorded-repeat audit](WORKSTATION-REPEAT-2026-12-11.md#offline-repeat-comparison--12-december) now separately checks metadata agreement and retained-output reproduction, with source changes and unavailable historical runtime dimensions visible. This is offline consistency, not independent review or final-run acceptance; it changes no recorded gate or threshold.

The [separate synthetic development pack](BILINGUAL-DEVELOPMENT-STRESS.md) adds 18 author-labelled pairs and coverage/shortcut checks. Its labels have no owner/independent review recorded, no model comparison ran and it is not in current execution selectors. It cannot substitute for the pending untouched evaluation, change the candidate freeze or close an acceptance gate.

The [development label packet](BILINGUAL-DEVELOPMENT-LABEL-REVIEW.md) is ready for human inspection at its exact dataset hash. All reviewer fields remain blank; author-key collapse and generation checks do not constitute review or approval. It is separate from the original 30-pair held-out review, which stays pending.

## Next local acceptance steps

| Dependency | Evidence/action needed | Boundary |
| --- | --- | --- |
| Independent labels | Owner's independent review of all 30 English–Arabic pairs: equivalence, expected answers and ambiguity; reviewer, reference, time and exact dataset hash | No approval has been recorded; do not fabricate one or run inference while pending |
| Existing-GPU startup | Host pressure, durable prefixes and a v2 run/source/floor/clock/liveness signal are recorded; owned CPU fixtures held/aborted as scoped. A validated model budget, continuous real-model supervisor/abort, VM/process attribution and WSL-failure-domain acceptance remain pending; cache parameters/restart cause are unresolved | Preserve failures and existing applications; the signal authorises no workload. No unchanged retry, memory-setting reduction, pagefile/WSL change or reset for a pass |
| Final comparison | Actual review plus explicit authorization to resume the pending run, viable existing hardware, committed reviewed inputs and complete before/after provenance | Do not substitute a development successor or lower settings/thresholds to obtain a pass |
| Release enforcement | Integrate/verify the frozen policy in the intended deployment; demonstrate real failing-candidate refusal, eligible promotion, persisted state and rollback to the intended artifact revision | CPU aliases/fixtures demonstrate controls only; staged real-model canary/rollback remain open |

The held-out corpus hash awaiting review is `e3e7b739df6ee42522704f35221ee50c33497078047bdbbc95ccc2858776bbfa`. The [actual review manifest](../evaluation/heldout-review-v2.json) is pending. Legitimate label corrections or later approval need their own documented review/evidence version; preserve the old pending-review snapshot rather than weakening its historical audit to appear green. Any successor selection needs an appropriate separate candidate/evaluation cycle. [Review binding and final-run controls](FINAL-QUALITY-PROVENANCE.md).

The [Windows journal evidence](WINDOWS-HOST-MONITOR.md) separates a normal 20-sample observation, synthetic floor input and termination of its own new observer. It does not establish WSL-restart survival, model admission/abort or inference/service recovery.

The [freshness fixtures](WINDOWS-HOST-MONITOR.md#windows-freshness-fixtures--12-december) add a bound run identity and owned-handle liveness signal, with a disposable CPU-timer abort and a synthetic stale-age hold. They do not close real-model supervision/budget or deployment gates; original v1 journals remain historical replay only.

The [owned-timer cleanup controls](WINDOWS-HOST-MONITOR.md#owned-timer-cleanup-fixtures--12-december) retain unconfirmed handles and prevent a successful fixture result when cleanup is uncertain. Native Windows cases confirmed active-timer termination/wait and naturally exited-timer wait; failure paths are fake-handle tests. These do not validate real-model ownership/abort or exhaustive resource cleanup.

The agreed [frozen policy](../evaluation/workstation-quality-policy-v1.json) remains:

| Dataset | Cases per language | Candidate minimum exact matches per language | Candidate required citation / abstention matches per language |
| --- | ---: | ---: | ---: |
| Exposed challenge | 9 | 8 | 3 / 3; no regressions on previously correct challenge cases |
| Fresh held-out | 30 | 27 | 10 / 10 |

Every baseline/candidate request must complete. Baseline is `task-routed`; frozen candidate is `bilingual-fewshot-v1`. The planned full final inventory is four variant/corpus evaluations and **156 scored requests**, reusing 78 unique case IDs / 39 bilingual pairs, of which 30 pairs are fresh. These are planned counts, not completed measurements or 156 independent examples. Internal warmup and health requests are outside that scoring inventory.

Keep the frozen cached Qwen2.5-3B-Instruct-AWQ revision `3559b226e8ce77211e2c1bd7ddfb7686fec4d6dd`, AWQ/float16, seed 0, temperature 0, top-p 1, 16 output tokens, 1,024 context, one sequence, eager mode and GPU memory fraction 0.55. A changed configuration needs a separately versioned matched baseline/candidate cycle; it cannot replace the original failed attempt with a pass. [Future-only final command and prerequisites](QUALITY-EXPERIMENT-2026-12-07.md#reproduce).

## Existing private staging information needed

Provide configuration identifiers and approved delivery references, not secret values in public reports. No private staging environment or staging access has been provided.

| Area | Required existing information/access |
| --- | --- |
| Gateway and network | Private HTTPS origin, deployment ID, exact commit/image digest, trusted CA, approved source network/VPN |
| Cluster and roles | Existing context/namespace, bounded rights for specified rehearsal workers, separate workload/reader/validator/promoter/metrics identities through existing secret delivery |
| Model workers | Pinned model/tokenizer/runtime manifests, signed catalog/verification key, upstream TLS delivery and approved cache/PVC paths; stable+candidate capacity or an explicitly accepted sequential outage |
| Shared state and restore | Restricted PostgreSQL connection with verify-full TLS, schema/backup access and a separate isolated restore target; no restore over live state |
| Observability and faults | Request/model correlation, GPU/session metrics, audit retention, approved alert destination/acknowledgement; named operator, exact fault targets, abort criteria, workload/SLO/RTO/RPO and rollback revision |
| Data and sign-off | Approved synthetic/de-identified documents, bilingual label review, processing/retention boundary and application/platform/operations acceptance references |
| Cost comparison | Approved matched managed comparator, equivalent quality/workload/settings/window and attributable receipts with common currency/scope; label estimates and assumptions |

No paid provisioning, external deployment, shared-state migration, credential change, unarchiving or merge follows from this handoff. [Full configuration/access checklist](PRODUCTION-READINESS.md#pending-private-staging-acceptance).

## Keep the acceptance scopes separate

The generic console `production_review` workflow compiles/imports evidence and operator attestations. Its exposed smoke examples and illustrative decimal minimums do **not** satisfy or change the frozen workstation gate. `quality_decision` can allow local quality only after its required gates pass; neither a console review nor `allow-local-quality` authorizes production traffic. Intended-deployment enforcement remains pending.

Historical worker restarts (27.9569 / 25.0660 s at `7c8e6c9`) recovered inference with a live temporary gateway. Caller-selected warm-peer gateway fixtures and tiny same-host PostgreSQL restoration are different scopes. Automatic ingress failover, off-host/PITR restoration, sustained serving and full-service recovery have not been accepted. CPU/Kubernetes CI and driver metadata cannot replace real-model/staging evidence. No attributable matched cost advantage is established. [Recovery scopes](WORKSTATION-REPEAT-2026-12-11.md) · [Gateway rehearsal](GATEWAY-CRASH-REHEARSAL.md) · [Restore rehearsal](POSTGRES-RESTORE-REHEARSAL.md).

Safe offline checks, requiring no model or staging deployment:

```bash
python -m rehearsal.quality_decision evidence/workstation-attempt-02-report-2026-12-11.json
# Expected exit 1 / block; invalid input exits 2.
python -m rehearsal.workstation_audit
# Expected exit 1 / verified historical consistency with release blocked.
```

Software verification is revision-specific. The [draft PR](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19) records publication CI and tested revisions; [verification history](LOCAL-VERIFICATION.md) retains local results and skips. This document supplies a handoff, not new measurements or independent acceptance.

Promotion-probe evidence (15 December 2026): [retained Arabic timeout and new per-request diagnostics](PROMOTION-PROBE-DIAGNOSTICS.md). The historical 271/272 completion remains incomplete despite green CI; timeout cause and live acceptance remain open.

Correlation evidence update (15 December 2026): [strict JSON decoding and retained failed traffic replay](CORRELATION-EVIDENCE-INTEGRITY.md). Ambiguous records are refused; the observed ConnectTimeout and open release/staging gates remain unresolved.

Workload cleanup update (15 December 2026): [request-owned capacity release and idempotent usage settlement](WORKLOAD-COMPLETION-OWNERSHIP.md). Duplicate cleanup cannot release another request or refund a settled charge; model/staging acceptance remains pending.

Document consumer update (15 December 2026): [normal completion envelope required before proposal review](DOCUMENT-COMPLETION-ENVELOPE.md). Malformed/truncated/refusal/tool responses fail closed; synthetic review does not establish model or pilot acceptance.

Document failure update (15 December 2026): [verified gateway correlation retained on failed/cancelled requests](DOCUMENT-FAILURE-CORRELATION.md). Inference completion remains separate from application acceptance; unverified receipts and partial output are not promoted.

Local release update (16 December 2026): [complete bounded smoke responses and approval revocation during revalidation](LOCAL-SMOKE-COMPLETION.md). This lightweight controller remains separate from managed/frozen quality acceptance.

Promotion traffic policy (16 December 2026): [strict observed-request gate and retained 333/334 blocking replay](PROMOTION-TRAFFIC-GATE.md). Every observed request must complete correctly with a matching checkpoint; this is separate from frozen model and live-staging acceptance.

Recovery evidence now requires a completed, correct baseline and post-outage probe. [Correctness-bound recovery](RECOVERY-CORRECTNESS.md) documents retry accounting, local fixture checks and the historical missing-baseline limitation; model and staging acceptance remain pending.

[Recovery deadline accounting](RECOVERY-DEADLINE-ACCOUNTING.md) retains inference attempts interrupted by the observer deadline, preserves external cancellation and rejects contradictory deadline claims in readiness review. No new model or full-service recovery acceptance is implied.

[Evaluation sampler validation](SAMPLER-EVIDENCE-INTEGRITY.md) rejects ambiguous JSON and malformed response frames, preserving failed-request denominators in synthetic quality/load checks. Historical scores remain source-bound; no new model or held-out acceptance is claimed.

[Failure-path audit collection](FAILED-REHEARSAL-AUDITS.md) runs offline evidence gates in separate non-cancelled CI steps, preserving the original failure and later audit reports. The archived retirement and traffic timeouts remain blocked and unresolved.

## Explicit advisory quality criteria

[Operator language floors](READINESS-QUALITY-CRITERIA.md) are now required when compiling measured quality with `rehearsal.production_review`: supply both `--minimum-english` and `--minimum-arabic`. Stricter report minima remain enforced; effective criteria are displayed and digest-bound for both hosting endpoints. This advisory compiler does not replace frozen final-release acceptance.

## Load-answer correctness

[Recorded probe answers and language mix](LOAD-PROBE-CORRECTNESS.md) now constrain hosting eligibility and advisory capacity separately from completion. Standard profiles require per-language `exact_match` counts; ineligible endpoints cannot support normalized cost comparison. This is summary consistency, not model, billing or production acceptance.


[17 December acceptance checkpoint](ACCEPTANCE-CHECKPOINT-2026-12-17.md) consolidates source `2d7710f49375ff9969f697fa324e88690434eaf0`: three passing 990-test CI suites, exact skips and read-only gate replays. Internal historical consistency is verified while release remains blocked. Review stays 0/30 and final inference paused; no new model/serving/recovery acceptance is claimed.
