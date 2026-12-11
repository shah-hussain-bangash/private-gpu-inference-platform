# Production readiness workflow

The Operations Console has three review tracks. **Real GPU serving** reviews hardware measurements, bilingual quality, and capacity. **Recovery and cost** reviews a timed recovery drill, a matched private and managed comparison, and attributable costs. **Staging controls** reviews identity, an isolated database restore, network isolation, alert delivery, and sign-off.

An archived review is operator-submitted evidence for one deployment and Git revision. The compiler checks linked source measurements and records their SHA-256 digests. The console validates the report format and revision. It does not independently authenticate the original evidence or authorize production traffic. Keep source artifacts and their approved reviewers in the team's evidence repository.

## 1. Real NVIDIA and vLLM run

Deploy the approved model on the GPU visible to `nvidia-smi` using the [GPU rehearsal guide](GPU-REHEARSAL.md). Record the actual Git SHA, model and runtime versions, device UUID, and workload limits. Use synthetic data. Agree latency, throughput and per-language quality thresholds before the run.

Create a private session report with sampled GPU metrics and a linked bilingual quality report:

```bash
python -m platform_local.session --gpu-uuid "$GPU_UUID" --origin "$GPU_GATEWAY" \
  --label private-gpu --revision "$GIT_REVISION" --model-revision "$MODEL_REVISION" \
  --runtime-revision "$RUNTIME_REVISION" --requests 40 --concurrency 2 --warmup 4 > private-session.json

CAPTURE_ID=$(python -c 'import json; print(json.load(open("private-session.json"))["capture_id"])')
python -m rehearsal.evaluate --origin "$GPU_GATEWAY" --label private-gpu-quality \
  --revision "$GIT_REVISION" --environment operator-approved-endpoint \
  --dataset bilingual-holdout-v1 --capture-id "$CAPTURE_ID" \
  --max-output-tokens 16 --min-exact-match 0.9 > private-quality.json
```

Use the pre-agreed quality threshold in place of the example `0.9`. Set `LOCAL_GATEWAY_TOKEN` through your credential mechanism for each approved endpoint. Keep it out of source and reports. A session needs at least one in-window GPU sample with memory and utilization values. Increase the allowed sample size or duration if the profile ends before a GPU reading is collected. See [session evidence capture](SESSION-EVIDENCE.md).

## 2. Recovery and attributable cost

With the same private session configured, start the observer and interrupt only the approved serving process in the rehearsal environment. Follow the prompts to restore it. The observer measures when successful inference returns and binds the record to the private capture ID.

```bash
python -m platform_local.recovery --origin "$GPU_GATEWAY" --label private-gpu-restart \
  --capture-id "$CAPTURE_ID" > recovery.json
```

Run the equivalent session against one approved managed endpoint with `platform_local.session --managed` and a linked `rehearsal.evaluate` report. Use the same code revision, dataset, load shape, warm-up and quality threshold. For cost, record actual positive attributable amounts for both runs using `--cost-amount`, `--cost-basis actual`, the same `--cost-currency`, and the same `--cost-scope`. Use a run scope backed by actual charges and retain the cost receipts. See [hosting comparison](HOSTING-COMPARISON.md).

## 3. Staging identity, restore, and attestations

With an approved HTTPS staging gateway, separate operator and workload credentials, and read access to its SQLite state, execute:

```bash
python -m rehearsal.staging_checks --origin "$STAGING_GATEWAY" --deployment "$DEPLOYMENT_ID" \
  --revision "$GIT_REVISION" --state-db "$AUTHORIZED_STATE_DB" > staging.json
```

Supply `LOCAL_GATEWAY_TOKEN` and `LOCAL_RELEASE_TOKEN` via your credential mechanism. The verifier sends a synthetic inference, tests anonymous and invalid requests and role separation, then validates a backup and restore in a separate temporary directory. It reads the live database and does not restore over it. Running in fixture mode cannot satisfy the staging track.

Run network isolation and alert delivery checks from the intended staging paths. Save the observed denied-access and paging results. Obtain application, platform, and operations acceptance. Record references to those external artifacts in an operator attestation file:

```json
{
  "deployment": "replace-with-your-deployment-id",
  "git_revision": "replace-with-tested-full-git-sha",
  "network": {"reviewer": "network-reviewer-id", "reference": "tested-network-evidence-id"},
  "alerting": {"reviewer": "oncall-reviewer-id", "reference": "alert-delivery-evidence-id"},
  "signoff": {
    "application": {"reviewer": "application-owner-id", "reference": "application-approval-id"},
    "platform": {"reviewer": "platform-owner-id", "reference": "platform-approval-id"},
    "operations": {"reviewer": "operations-owner-id", "reference": "operations-approval-id"}
  }
}
```

Omit any entry while it is pending. The compiler records these items as **Attested**. The console keeps measured checks separate from operator attestations.

## Compile and archive

Use measured files if available. Each input group can be omitted to leave its check pending. Set the pre-agreed capacity and recovery thresholds when compiling.

Pass the application owner's task minimums as `--minimum-extraction`, `--minimum-citation`, or `--minimum-abstention`. Each configured decimal minimum applies to English and Arabic independently on both endpoints. The imported report shows the private endpoint's task scores and marks any failed language. Either endpoint failing the bilingual policy blocks the hosting and cost checks.

```bash
python -m rehearsal.production_review --revision "$GIT_REVISION" --deployment "$DEPLOYMENT_ID" \
  --private-session private-session.json --private-quality private-quality.json \
  --recovery recovery.json --managed-session managed-session.json --managed-quality managed-quality.json \
  --staging staging.json --attestations attestations.json \
  --max-p95-first-delta-ms 1500 --max-p95-completion-ms 8000 \
  --min-throughput 1 --max-recovery-seconds 60 > production-review.json
```

Open **Operations Console → Production readiness → Reports and history → Import report**, and select `production-review.json`. In a managed workspace, authenticate as a release operator first. The console requires the evidence revision to match its deployed commit. Failed checks are retained. If a check fails its target, the compiler still emits the report and returns exit status 1. An invalid or mismatched input returns status 2. Benchmark and staging fixture reports cannot pass real GPU or staging checks.

## Pending private staging acceptance

Current local GPU readiness is also unresolved: [the latest unchanged-settings attempt failed during cache allocation](WORKSTATION-STARTUP-FAILURE-2026-12-11.md) before quality/load/restart measurements. Nominal free-memory checks did not predict successful startup. Resolve capacity/allocator feasibility under an approved existing environment and retain a matched comparison before treating earlier successful measurements as current acceptance.

No private staging environment is available. Local work does not authorize resources, deployment, credential changes, shared-state migration or merging. Fresh held-out inference is explicitly pending. The historical `bilingual-holdout-v1` example above is exposed regression data, not final acceptance.

Before a later staging run, provide approved existing configuration/access:

| Prerequisite | Required information and access |
| --- | --- |
| Independent labels | Review all 30 pairs; record corrections/approval against exact v2 hash, reviewer, reference and time; commit approved manifest and keep candidate frozen |
| Gateway | Private HTTPS origin, deployment ID, exact Git SHA/image digest, trusted CA and allowed source network/VPN |
| Cluster and identities | Existing kubeconfig/context/namespace; bounded inspection/restart rights for specified rehearsal workers; separate workload, reader, validator, promoter and metrics identities through existing secret delivery |
| Model workers | Signed catalog/independent verification key, pinned model/tokenizer/runtime manifests, TLS/upstream secrets and approved cache/PVC paths; capacity for stable+candidate or explicitly accepted sequential outage |
| Shared state | Restricted PostgreSQL DSN with verify-full TLS, current schema, backup access, isolated restore target; never restore over live state |
| Observability | GPU/request/session metrics, request/model-revision correlation, independent audit archive, retention, approved alert destination and on-call acknowledgement |
| Failure plan | Agreed load, SLOs, RTO/RPO, exact gateway/worker targets, abort criteria, retained rollback revision and named operator |
| Application/data | Approved synthetic/de-identified documents, independent bilingual labels, real application telemetry correlation, processing boundary and retention review |
| Costs/acceptance | Approved matched managed comparator, same settings/load window, attributable receipts/currency/scope; application/platform/operations reviewers |

After final local quality passes, integrate the frozen count policy into release enforcement. Demonstrate a real failing candidate blocked, eligible promotion only after all required gates pass, persistence through gateway replacement and rollback to the approved model/artifact revision. Separately time inference restart, gateway failover, isolated database restore and full service recovery. Keep CPU/Kubernetes fixtures labelled as rehearsals and archive failures/pending gates. No private cost advantage is established.

## PostgreSQL restore verifier

Use the [content/sequence restore runbook](POSTGRES-RESTORE-REHEARSAL.md) for the new bounded verifier and its disposable CI scope. Source/target quiescence, separate empty target, matching clients and authorized private service-file delivery remain prerequisites. CI fixture results cannot satisfy private staging, off-host retention or full service recovery acceptance.

## Gateway process failure acceptance

The [new local/CI crash rehearsal](GATEWAY-CRASH-REHEARSAL.md) is caller-directed standby evidence with deterministic models and disposable state. It does not satisfy production ingress failover, database failover, GPU availability or full service recovery. Capture actual ingress health-check withdrawal, interrupted/non-retried requests, surviving routes and request/revision correlation in approved private staging separately. Held-out quality acceptance remains pending.

## Final comparison provenance

The [profile boundary regression evidence](GPU-TELEMETRY-LIFECYCLE.md#profile-boundary-failure-handling) is mocked software behavior only. It stops later profiles and preserves failure causes; it does not establish immediate in-flight abort, an end-to-end RTO or private-staging acceptance. Held-out review/final inference remain pending.

The [telemetry cleanup guard](GPU-TELEMETRY-LIFECYCLE.md) has mock/CPU ownership tests and one read-only shared-device snapshot, including retained failed experiments. It does not demonstrate real GPU-driver failure recovery, inference RTO, host-loss cleanup or private-staging acceptance. Pending held-out review/run and all enterprise acceptance dependencies remain open.

The [post-start GPU discovery change](SERVING-SOURCE-PREFLIGHT.md#post-start-gpu-discovery) has CPU/mock tests and a read-only single-device smoke check only. It adds no new inference, load or recovery evidence. Multi-GPU/MIG placement, real-driver failure acceptance for [telemetry cleanup](GPU-TELEMETRY-LIFECYCLE.md), private staging and final held-out acceptance remain pending.

The [pre-start metadata deadline tests](SERVING-SOURCE-PREFLIGHT.md#bounded-pre-start-metadata) cover local mocked failures and one disposable CPU helper only. They do not demonstrate a real GPU-driver timeout/recovery, inference restart, full service recovery or private-staging acceptance. Final held-out review/run remains pending.

The [offline workstation audit](WORKSTATION-EVIDENCE-AUDIT.md) checks the retained artifact/replay chain and emits a blocked ledger; CPU CI retains it. This is a reproducibility check for the curated pending-review snapshot, not new model evidence or private-staging acceptance. Later legitimate review/compiler changes require versioned evidence rather than weakening the audit.

The [completion/finalization consistency gate](FINAL-QUALITY-PROVENANCE.md#completion-and-finalization-consistency) requires a complete final report with no recorded failures or active evaluation. The dated GPU serving report now fails this gate for missing final-envelope metadata; its original measurements and decision stay intact, and a separate replay records the change. This closes no held-out, staging, cleanup or production acceptance gate.

The [held-out copy guard](FINAL-QUALITY-PROVENANCE.md#held-out-dataset-copies-and-review-identity) prevents accidental review bypass through copied files and binds approval to loaded corpus bytes. Its tests use exposed synthetic cases and mocked requests; they do not approve labels, authenticate reviewers, execute fresh held-out inference or close staging acceptance.

The [semaphore follow-up](SEMAPHORE-WARNING-2026-12-11.md) demonstrates a warning-compatible automatic-cleanup scenario on one CPU child. It does not close the actual vLLM unregister-cause, all-resource cleanup or enterprise acceptance dependencies. Original GPU warnings and fresh held-out/staging gates remain retained.

The [11 December real GPU repeat](WORKSTATION-REPEAT-2026-12-11.md) reproduces exposed quality and validates two controlled worker restarts under current lifecycle code. It leaves the unsafe Arabic regression, unreviewed fresh corpus, missing final-run envelope, semaphore warnings and private staging/enterprise dependencies open. This is not final or production acceptance; [every compiler gate is listed explicitly](WORKSTATION-REPEAT-2026-12-11.md#release-ledger).

[Serving source attribution and failure retention](SERVING-SOURCE-PREFLIGHT.md) are covered by disposable-Git/mocked-pipeline tests only. Source-tree output, caught-error redaction and atomic progress retention are verified within that software scope; hard kill and persistence/cleanup hangs remain open. The shared runtime's pending-creation adoption has separate mocked/disposable-CPU evidence below. No latency, throughput, GPU-memory or inference-recovery measurement is added, and held-out/staging acceptance remains pending.

[Owned-runtime lifecycle guards](OWNED-RUNTIME-LIFECYCLE.md) have fourteen mocked checks plus two real disposable POSIX CPU-child fixtures for TERM/KILL exit and reaping. Post-kill confirmation is bounded; unconfirmed exit retains state and blocks replacement start. Default wait bounds are asserted by mocks; the real escalation fixture uses shorter test-only waits. Non-returning/failed factories, arbitrary descendants and hard host loss remain limits. This is not real-model recovery, a production RTO or staging acceptance.

Development failure-retention checks preserve diagnostic evidence and completed cohorts; they are [mocked software checks](DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts), not GPU restart/full-service recovery or fresh quality acceptance. Held-out review/final inference and staging remain pending.

Development source binding is covered by [disposable checkout tests](DEVELOPMENT-PLAN-PREFLIGHT.md#development-source-attribution). It prevents accidental launch-path attribution errors; it does not establish source authenticity, independent labels, fresh quality or staging acceptance.

The [exposed-data development preflight](DEVELOPMENT-PLAN-PREFLIGHT.md) prevents invalid/repeated/fresh-corpus plans from starting runtime work. Mocked software checks add no independent labels, final inference or staging acceptance.

Final source identity now binds to the runner's checkout, avoiding accidental attribution to a different launch directory. [Disposable Git/software checks](FINAL-QUALITY-PROVENANCE.md#source-checkout-binding) validate this behavior; they do not close held-out or staging acceptance.

The [final quality provenance controls](FINAL-QUALITY-PROVENANCE.md) verify cached files against the archived baseline before startup, record runtime/GPU metadata, and require matching before/after artifacts, frozen settings and successful execution. Metadata alone cannot authenticate a model or establish hardware isolation. Historical reports retain their original missing observations; held-out review and inference remain pending.

The same controls now reject malformed held-out review metadata and require the suite's captured review to match the current approved manifest with review time before run start. This does not approve the pending labels, authenticate a reviewer or integrate the workstation policy into serving enforcement. Independent review and later staging acceptance remain separate prerequisites.

The final runner also retains caught cleanup/source/decision failures with blocking outcomes and replaces reports atomically. A preserved older file after a failed save is not the current attempt's evidence; verify revision/time and command status. Mocked-runtime/filesystem tests do not satisfy GPU recovery, host-loss durability, private staging or final quality acceptance.

Before constructing the runtime, an authorized attempt must persist a blocked pre-start checkpoint outside the source checkout and pass a source recheck. Use a unique output file in an existing directory; reusing a name replaces the older report. This tests present writability, not reserved capacity or guaranteed later persistence. Pending review still prevents even this attempt checkpoint from being created.

Final local quality evidence also requires complete per-request generation observations across both variants/corpora. Token sums, tokenizer counts, frozen sampling/output settings and reserved/observed context must agree; stop/length finishes are profiled separately without a new stop-only threshold. Missing historical telemetry keeps evidence failed. Consistent metadata does not establish an honest worker or independent semantic quality; private staging and all other acceptance gates remain required.

The comparison baseline prompt is now checked against the original archived digest before final startup, with the exact reference captured for offline binding. Current rules match the original baseline. Missing/ambiguous references or baseline drift fail closed and need a separately documented comparison cycle; they do not authorize changing the pending labels or frozen criteria.

A later [instrumented GPU diagnostic](WORKER-SEMAPHORE-TRACE-2026-12-11.md) identifies one warning resource as the model-loading progress-bar lock and observes successful automatic unlink. Why normal finalization omitted unregister remains unresolved. This narrows one local observation, closes no production gate and leaves independent held-out/staging acceptance pending.
