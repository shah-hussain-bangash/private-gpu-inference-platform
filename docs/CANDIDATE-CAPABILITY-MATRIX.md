# Candidate and capability matrix

[Backup portability evidence](BACKUP-PUBLICATION-PORTABILITY.md) supersedes the two functional Windows errors with a passing 58-test selection and explicit directory-sync/ACL/symlink limitations. It does not change real-model, human-review or staging acceptance.

[Current concise capability classification and prioritized acceptance backlog](DEVELOPMENT-STATUS.md) starts from inspected source 551c77c and unchanged main/older PR heads. The [durable replay-intent change](DURABLE-EVIDENCE-CHECKS.md) closes the tested default restart/dual-write gap, alongside strict readiness and bounded stream delivery; model/human/staging acceptance remains open. Earlier checkpoint counts below are historical.

## Software verification checkpoint — 16 December 2026

Source `15a5605a99dfdb29ab2bc520df9bd673590b1fb9`, tested merge `bb9aaf3453efd908d42eaaa95d4edbb4bb102ba8`: engineering, PostgreSQL and CPU CI passed 803 tests each, skips 4/4/7, coverage 77%. [Complete aggregate](../evidence/failure-path-audits-ci-49735454895.json) binds the actual reports and three separate audit steps. Its successful rehearsal does not demonstrate scheduling after an actual new failure. [Archived preceding failure](FAILED-REHEARSAL-AUDITS.md) remains blocked and unresolved. No independent/model/staging acceptance follows from these passes.

Historical worker restarts recorded correct post-outage answers but omitted baseline correctness; they cannot meet the newer criterion retrospectively. [Field inventory and limits](RECOVERY-CORRECTNESS.md). Model-quality results and the final held-out pause are unchanged.

Inspected candidate: **PR #19**, `quality/bilingual-evidence`, source `e162f10141aaba2508cb35b6203294c65dc3b4f4`. Main is `a6f175441ddb88dfa6e347464268d6a886499188`; it has zero commits absent from this candidate, which has 105 additional commits. Continue this candidate without merging or rebasing other work. **Overall release remains blocked.**

## Branch reconciliation — 14 December 2026

| PR / exact head | Findings | Candidate decision |
| --- | --- | --- |
| #3 `c145f1ebe37da2f8f8274fec49ba32453f67fdd0` | Five changed paths. Raw December 4 workstation evidence is byte-identical in #19. Challenge JSON is semantically equal but its exact bytes differ; evaluator/docs have evolved. Head is not an ancestor; #19/#3 have 124/6 exclusive commits. | Evidence/capability incorporated in evolved form; preserve #19's frozen bytes. Do not merge the old evaluator/dataset snapshot. |
| #4 `a4189b0cd89b83eb351fc5fdd873f67c4e3d836b` | Based on #3; 17 intrinsic changed paths, all present in #19. Docker inputs/architecture image match; console route/UI/tests/screenshots have evolved. #19/#4 have 124/8 exclusive commits. | Existing console features retained; screenshots and older UI are superseded, not missing capabilities. No bulk cherry-pick. |
| #12 `250a9aaf9d76f830f5e6c169f683d16b9d6d018b` | Four changed paths, overlapping evaluator/tests/workstation docs. Its failed experiment report was absent from #19. #19/#12 have 114/2 exclusive commits. | Retain the missing historical failure bytes, without registering or selecting its prompt. |

The [reconciliation ledger](../evidence/candidate-reconciliation-2026-12-14.json) binds per-file Git-blob digests and semantic comparisons. Ancestry and file presence alone do not prove feature equivalence. PR #4's intrinsic comparison is against #3; its main-fork comparison also includes #3's five files.

PR #12 reported measured source `c5500af4faec2a1ae1a6e9d3375aab42795e6213`. Its `procurement-bilingual` candidate scored **EN 5/9, AR 5/9, citations 0/3 each** versus task-routed EN 8/9, AR 5/9. Both missed the recorded challenge policy. The [original report](../evidence/rtx3080-procurement-bilingual-paired-2026-12-05.json) is historical reported evidence, not a new replay or accepted candidate. Later frozen `bilingual-fewshot-v1` is distinct; tuned v3/v4 successors are exposed development experiments, not replacements for its pending contract.

## Claims and evidence

Code claims below refer to inspected #19 source `e162f10141aaba2508cb35b6203294c65dc3b4f4`; measured-source identities are specified separately. New publication hashes are recorded in PR #19. Later containment work is separately bound by the source hashes in its foundation ledger.

| Capability | Evidence / exact measured source | Scope and status |
| --- | --- | --- |
| Gateway chat/models/authentication and release/operator controls | [Capability tests](../tests/test_inference_capabilities.py), [release tests](../tests/test_managed_release.py), [architecture](ARCHITECTURE.md) at inspected source | Software/fixture checks; intended private identity/network acceptance pending |
| Bilingual real-GPU challenge | [December 11 run](WORKSTATION-REPEAT-2026-12-11.md), source `7c8e6c993227b6029a39aabfe42b0c3336c26254` | Historical baseline EN 8/9, AR 5/9 → frozen 9/9 each; old-holdout Arabic abstention regression retained |
| Serving capacity and worker restart | Same exact measured source/report | 120 measured requests; short fixed-order profiles and two worker restarts; no sustained capacity, ingress or full-service acceptance |
| Startup failure retention | [OOM report](WORKSTATION-STARTUP-FAILURE-2026-12-11.md), source `9cb5699a71d3696694af9143c0794c5740ec8231`; [later interruption](WORKSTATION-INTERRUPTION-2026-12-11.md) retains its own exact source | Failed/incomplete, not repaired; WSL restart cause and cleanup unresolved |
| External host observer / CPU owner | [Source-pinned controls](WINDOWS-HOST-MONITOR.md) | Native Windows observation/CPU fixture evidence; continuous model/descendant supervision not accepted |
| Atomic release rollback | [SQLite](ROLLBACK-AUDIT-ATOMICITY.md), [PostgreSQL](POSTGRES-ROLLBACK-AUDIT-FAULT.md), PostgreSQL source `11d8de1c6477e9a7087dd40d10e63426686ebbdc`, merge `57c8060d83a438cbae1acfd6ba9f37f970aaf977` | Synthetic transaction fault/reopen/retry; no real-model rollback or database failover |
| Kubernetes fixture controls | [Retained connection failure](KUBERNETES-CONNECTION-FAILURE-2026-12-12.md), source `511cc5de1a86f81fc926668b55102ed34d35de90`, merge `fa64bb06293bb27885cc8af6d21f00417289465d` | Failed continuity remains retained; later green drills do not establish a fix |
| Independent bilingual acceptance | [Pending manifest](../evaluation/heldout-review-v2.json), [frozen policy](../evaluation/workstation-quality-policy-v1.json) | Pending owner-independent review and explicit final-run resumption; no inference authorized |
| NAWA / routing / staging / cost | [Pilot protocol](NAWA-PILOT-ACCEPTANCE.md), [staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance), [hosting comparison](HOSTING-COMPARISON.md) | Application and intended-environment acceptance pending; no verified private-cost advantage |

## Prioritized executable gaps

| Priority | Deliverable | Required proof / dependency |
| --- | --- | --- |
| P0 | Owned model containment and supervision | [Containment primitive](WORKLOAD-CONTAINMENT.md) and [CPU-only external bridge](EXTERNAL-WATCHDOG-BRIDGE.md) now implement the software path, with a native refusal/cleanup observation. The [fixed descendant fixture](CPU-DESCENDANT-SCENARIO.md) now has native CPU lifetime and simulated receipt checks; actual delegated containment, model-specific admission/readiness and reviewed budgets remain pending. New-child containment before model exec; relevant descendants, external fresh host signal, explicit abort, outside-WSL journal, wait/empty-scope receipts and refusal of uncertain overlap. Existing timer/process-group checks do not supply this. |
| P0 | Startup feasibility | [Current read-only points](../evidence/workstation-feasibility-points-2026-12-14.json) show nominal GPU headroom and cgroup v2, but no writable delegation or validated host/model budget. Present a bounded experiment after implementation; no automatic startup or workstation intervention. |
| P0 | Independent bilingual review | Exact existing 30-pair packet for a qualified reviewer; actual approval/corrections and versioned trail. Continue unrelated engineering; do not consume or retarget the held-out corpus. |
| P1 | Authorized known-task caller contract | [Explicit task API](KNOWN-TASK-CONTRACT.md) now implements per-subject task/model permission, optional raw-chat restriction, strict parsing and pre-inference clarification, with English/Arabic/mixed synthetic contract checks. New task prompt quality remains unaccepted; semantic intent conflict and inferred routing require a separate reviewed evaluation. A separate [synthetic workflow](SYNTHETIC-DOCUMENT-JOURNEY.md) now checks document ACL/correlation; real source/identity and task-quality acceptance remain pending. |
| P1 | Frozen release-policy enforcement | [Legacy managed release guard](RELEASE-EVIDENCE-BINDING.md) now binds actual prompt/model alias, dataset, verifier sources, catalog fingerprint and retained report; observed drift revokes approval/canary with tested generation/audit controls. [Frozen workstation evidence admission](FROZEN-RELEASE-ADMISSION.md) is now connected as an explicit mode, with real pending-state refusals and positive protocol fixtures. Actual independent review/final suite, verified live weights/runtime/prompt identity and intended-deployment acceptance remain pending. Console/legacy approvals cannot substitute for those gates. |
| P1 | NAWA document journey | [Synthetic document circuit](SYNTHETIC-DOCUMENT-JOURNEY.md) now implements source/access/request/revision/task receipt binding, exact span verification, separate-role review and atomic audit/version/failure controls. Author-defined fixture facts and simulated reviewers are not actual independent acceptance. Approved representative documents, real source/IAM integration, named human reviewers and model/application evaluation remain pending. |
| P1 | Layered recovery diagnosis | Reproduce/locate TCP failures using new network evidence rather than attributing cause from missing logs; keep worker/gateway/ingress/database/off-host/full-service results separate. |
| P2 | Staging / matched cost / operator truth | Existing approved environment and identities, named operators/targets/alerts; matched quality/workload/cost scope. Paid comparisons/deployment deferred; current/historical metrics and blocked reasons remain explicit. |

The pinned model nominally budgets 5,632 MiB at fraction 0.55 on 10,240 MiB total; a point saw 7,925 MiB free. This arithmetic is **not startup feasibility acceptance**: the same profile previously failed cache allocation despite nominal headroom. Host commit, WSL availability and GPU figures were separate shared-machine points, not attributable peaks or reserved capacity. No model, CUDA allocation probe, WSL restart/reset, credential/system setting or existing service was changed during this inspection.

[Worker declaration milestone](WORKER-IDENTITY-CONSISTENCY.md): executable opt-in per-response pin checks and changed-pin approval revocation pass synthetic tests. Live manifest production and loaded model/runtime/prompt/profile verification remain P1 dependencies; this does not close real serving identity acceptance. Source/test hashes and 97 preserved artifacts are in the linked aggregate.

[Offline manifest milestone](OFFLINE-WORKER-MANIFEST.md): staged-byte verification, strict catalog binding and pre-HTTP generation-profile refusal are implemented/tested. Source/test hashes and 98 preserved artifacts are retained. Actual manifest issuance from a loaded worker, prompt application and real-model/staging acceptance remain P1 dependencies.

[Network diagnostic milestone](NETWORK-COUNTER-DIAGNOSTICS.md): bounded namespace-aware counter capture and noncomparable-state refusal are implemented with local parser/stub/native evidence. Source/test hashes and 100 preserved artifacts are retained. Actual connection-failure cause, real ingress availability and layered recovery acceptance remain P1 dependencies.

[Local hold milestone](LOCAL-EVIDENCE-FENCE.md): optional independent SQLite ceiling persists through primary audit failure and new gateway processes; equivalent JSON policy values now hash consistently. Five process observations and 103 preserved artifacts are retained. Dual persistence failure remains unprotected, shared fencing is unsupported, and real-model/staging acceptance remains pending.

[Process-owned approval milestone](PROCESS-OWNED-APPROVALS.md): an optional single-instance scope blocks foreign saved candidate approvals after construction even when both hold writes fail. Fresh approval is required after reconstruction; persistent/default mode retains its negative control. Four process probes, an owned fork and 107 preserved artifacts are retained; shared/staging/model acceptance remains pending.

[Stream-contract milestone](UPSTREAM-STREAM-CONTRACT.md): identical malformed fixtures completed 4/4 on the original adapter and are rejected 4/4 by the corrected state checker; usage from failed streams is not retained. Expanded/related checks and 110 prior artifacts are retained. Protocol framing and Arabic literal preservation do not accept semantic language quality or real-worker/runtime compatibility.

Usage-accounting update (15 December 2026): [validation, conservative reservations and fixture evidence](USAGE-ACCOUNTING-INTEGRITY.md). Invalid usage cannot refund a counted prompt reservation; live model and staging acceptance remain pending.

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


[17 December acceptance checkpoint](ACCEPTANCE-CHECKPOINT-2026-12-17.md) consolidates source `2d7710f49375ff9969f697fa324e88690434eaf0`: three passing 990-test CI suites, exact skips and read-only gate replays. Internal historical consistency is verified while release remains blocked. Review stays 0/30 and final inference paused; no new model/serving/recovery acceptance is claimed.


[Retained switchback failure and pre-cleanup diagnostics](SWITCHBACK-FAILURE-CAPTURE.md) preserve the 17 December English ConnectTimeout as a blocking offline replay. Only failed/blocked owned CPU stages add filtered snapshots and fixed held-stream markers; original results and thresholds remain. No network-cause fix, model acceptance or live staging is claimed.


[Bounded diagnostic capture](CORRELATION-CAPTURE-BOUNDS.md) adds a collector-group deadline, per-command kill escalation, a sixteen-pod log cap and explicit timeout markers. Partial evidence and original gate outcomes remain; this is diagnostic process control, not serving recovery or a network-cause fix.


[Capture-marker audit controls](CAPTURE-MARKER-AUDITS.md) block explicit error or incomplete-capture sentinels even when request receipts match. Marker bytes are digest-bound without content export; legacy marker absence is not proof of completeness. Original quality gates, failures and acceptance dependencies remain unchanged.


[Development phases in the dashboard and portal](DEVELOPMENT-PHASES-UI.md) share a read-only seven-phase catalog, recorded review metadata and evidence/prerequisite links. The protected console API retains reader authorization; public demo data excludes private reviewer fields. Planning status does not approve labels, start workloads or authorize release.


[Approval ownership in operations and handover](APPROVAL-POLICY-VISIBILITY.md) now uses the running gateway assessment alongside persisted state. Foreign/inherited/unavailable ownership holds relevant controls and labels stored canaries accurately; default persistent limitations and all server gates remain. No policy was enabled or distributed durability/production acceptance claimed.


[Windows fault-fixture cleanup](WINDOWS-FAULT-FIXTURE-CLEANUP.md) closes six test-only SQLite handles explicitly while preserving transaction and fault assertions. The previously failing 38-test selection now has zero errors; runtime durability and acceptance dependencies remain open.


[CPU watchdog finalization](WATCHDOG-FINALIZATION.md) now attempts every owned file close after journal/write/close failure or cancellation while retaining the blocking claim on uncertainty. Three pre-fix failures are retained; native Windows verification passes 68 tests with ten Linux-only skips. This does not accept real-model supervision or staging.


[Interrupted helper scope validation](BRIDGE-SCOPE-DRAIN.md) applies normal scope checks while draining pending replies. Late preparation binds cleanup to the same scope; invalid or changed identities remain unconfirmed. Five pre-fix failures are retained; native Windows verification passes 77 tests with ten Linux-only skips. No real-model or kernel-containment acceptance is implied.


[Cancellation during owned-scope abort](CGROUP-ABORT-CANCELLATION.md) now attempts owned-scope cleanup after handled child-cleanup cancellation, retains uncertain receipts/claims and re-raises the original interrupt after releasing the lock. Two pre-fix failures are preserved; native Windows verification passes 101 tests with 30 Linux-only skips. Actual delegated containment and real-model supervision remain unaccepted.


[Cancellation during CPU bridge cleanup](BRIDGE-CLEANUP-CANCELLATION.md) now attempts owned launcher wait and independent pipe closure after handled cancellation, preserves the first interrupt and never caches cancelled cleanup as success. Two pre-fix failures are retained; native Windows verification passes 109 tests with 30 Linux-only skips. Actual remote-scope/model acceptance remains pending.


[Native observer stop correctness](OBSERVER-STOP-CORRECTNESS.md) separates signal, wait and parent-log cleanup while preserving uncertainty/cancellation. Three pre-fix failures are retained; Windows selection passes 118 tests with 30 Linux-only skips. Two real owned read-only observers stopped in 0.002707 s normally and 3.012577 s with injected cancellation/timeout/kill. These are observer intervals, not model or service recovery acceptance.


[CPU helper cleanup lifecycle](HELPER-CLEANUP-LIFECYCLE.md) refuses prepare/release after cleanup starts, even if cleanup is empty, unconfirmed, failed or interrupted. Abort/exit receipt handling and explicit cleanup retry remain available. Two pre-fix failures are preserved; Windows selection passes 124 tests with 31 platform skips. Linux pipe/CI results are separately source-bound; no model or kernel acceptance is implied.


[Guarded helper finalization](HELPER-FINALIZATION.md) forces nonzero exit after final cleanup failure/unconfirmed status and attempts sanitized phase/primary-error reporting. Two pre-fix boundary failures are retained; Windows selection passes 131 tests with 32 platform skips. The Linux no-workload child-process fault check is separately source-bound in CI; no model/kernel or recovery acceptance is implied.


[Uncertain cgroup creation](CGROUP-CREATION-UNCERTAINTY.md) now retains the claim when directory creation may have occurred without an ownership receipt. Unknown scopes are not adopted/removed or called empty; known owned cleanup and exclusive-refusal behavior remain. Two pre-fix failures are retained; Windows selection passes 137 tests with 32 platform skips. These are ordinary filesystem fault fixtures, not kernel/model acceptance.


[Startup pipe cleanup](STARTUP-PIPE-CLEANUP.md) independently attempts remaining descriptors, preserves primary failure/cancellation and avoids retrying an uncertain write close by number. Unconfirmed closure retains the claim. Two pre-fix failures are retained; Windows selection passes 144 tests with 32 platform skips. New cases use simulated descriptors/factories, not real pipes or kernel/model acceptance.

[Backup copy-budget evidence](BACKUP-COPY-BUDGET.md) closes the reproduced SQLite lock-retry wait with cooperative progress checks and isolated cleanup/retry controls. Verified locally with 64 related tests and two explicit capability skips. Hard I/O deadlines, live/off-host restore, model quality and staging acceptance remain unverified.

[Shared restore-copy deadline](RESTORE-COPY-BUDGET.md) closes the separate reproduced SQLite restore retry wait and prevents a second-stage budget reset. Locally verified with actual owned contention and controlled-clock copy cases; 78 related tests, two platform skips. Whole-command I/O bounds, representative/off-host recovery and live acceptance remain open.

[SQLite declared logical restore fidelity](SQLITE-RESTORE-INTEGRITY.md) now blocks four reproduced parent false acceptances and verifies schema, typed visible rows and AUTOINCREMENT state against the isolated snapshot. Verified with 85 local tests and two capability skips. Physical/implicit-rowid equivalence, independent source authenticity, representative/off-host restore and staging remain unaccepted.

[Identity-response contract checks](STAGING-RESPONSE-CONTRACT.md) close nine reproduced false observations and three body-shape crashes in synthetic role probes. Verified locally with 92 related tests and two capability skips. Coherent wrong answers intentionally remain a separate quality concern; real private identity, loaded-model provenance and staging acceptance stay open.

[Advisory staging evidence consistency](STAGING-EVIDENCE-INTAKE.md) closes eleven reproduced false passing restore classifications and converts two malformed-shape crashes to explicit input errors. Current logical proof and count/type/scope invariants are required; legacy reports remain retained as insufficient evidence. Intended identity, authenticity, actual release enforcement and staging acceptance stay open.

[21 December failed switchback](KUBERNETES-SWITCHBACK-FAILURE-2026-12-21.md) retains source `5fec940` and its source-bound ZIP. Restored route metadata matches origin, but one English TCP-connect timeout blocks serving correctness. Passing earlier fixture stages and unit suites do not establish full recovery or diagnose cause; overall acceptance remains blocked.

[Early promotion failure diagnostics](PROMOTION-ROUTE-FAILURE-CAPTURE.md) now include the three previously omitted early admission route stages in failure-only bounded capture. Four new POSIX stub methods target this gap; native execution was unavailable during preparation. Actual failure-triggered cluster capture, network cause, real-model quality and staging remain separate acceptance dependencies.
