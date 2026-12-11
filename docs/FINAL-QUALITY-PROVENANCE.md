# Comparable final quality evidence

Final held-out inference remains pending independent label review. This change adds reproducibility controls and tests; it does not run that evaluation, approve labels or change frozen criteria.

## Report storage parent and symlink boundary

The shared development/serving report guard now checks both the resolved **parent directory** and resolved destination against the source checkout. The final runner delegates to that same guard. This matters because atomic `os.replace` replaces a file symlink itself: a symlink stored inside the checkout can point outside, pass a destination-only check, then be replaced by a report inside the checkout. Both existing and dangling in-checkout file symlinks are now refused before report writing.

At pre-fix `999a0e5501f09c1f46fab196ecb4b79f7f47f566`, the [temporary POSIX filesystem tests](../tests/test_report_symlink_boundary.py) recorded four failed subcases across the shared/final checks. The existing-target fixture actually replaced its disposable in-checkout symlink with a blocked synthetic report while preserving the external target. No real report, credential or repository source path was used. The dangling aliases were also accepted. Two controls already behaved correctly: an external file symlink pointing into the checkout was refused, and a directory symlink whose actual report storage is outside remained usable. This is a path/storage-boundary defect, not demonstrated model startup, data exfiltration or candidate promotion.

The corrected four tests pass, with all 22 existing final-retention/progress tests. The safe directory-alias control still writes only into its external temporary directory. [Failure and verification ledger](../evidence/report-symlink-boundary-2026-12-11.json) retains exact source/test hashes and the unchanged historical evidence. These are POSIX temporary-symlink fixtures run under WSL/Linux; native Windows junction/symlink behavior is not independently accepted by them.

```bash
python -m unittest discover -s tests -p test_report_symlink_boundary.py -v
python -m unittest discover -s tests -p 'test_final*.py' -v
```

For the pre-fix reproduction, copy only the new test into a disposable checkout of the recorded revision. It creates/replaces only its own temporary symlinks and blocked fixture report; do not reproduce by replacing paths in a serving checkout.

This checks the existing path layout, not races where another actor changes parent directories/symlinks after checking. It does not reserve a unique report filename, prevent replacement of an existing external report or turn the low-level writer into a filesystem sandbox. Continue using fresh private outside-checkout destinations. Atomic checkpoint behavior, source/review preflight, frozen inputs, model settings and quality thresholds remain unchanged. No held-out/model request, serving/recovery measurement or independent acceptance occurred.

## Completed evaluation progress checkpoints

The final runner now atomically saves each completed **evaluation run: one prompt variant on one corpus**, before starting the next. A successful full attempt has four such runs across the challenge and held-out corpora. Each intermediate report has `report_stage=in-progress`, execution/evaluation still `running` and the original blocked decision. The completed run is appended and its `active_evaluation` marker cleared before saving. An `in-progress` checkpoint cannot satisfy the existing final execution gate or authorise promotion.

If a progress write fails, later evaluations are not started. The runner retains the completed run in memory, attempts its existing cleanup/final report and reports failure at `evaluation-checkpoint`. If final persistence also fails, the latest successfully replaced checkpoint remains. If cancellation interrupts a later evaluation and final saving fails, cancellation still propagates and the earlier blocked progress file remains. A checkpoint is **not a finalization/cleanup receipt**: inspect its phase, statuses and missing finalization fields.

At pre-fix `223427f385e8168dc7b749679afc6122822a3a4e`, all four [mocked progress tests](../tests/test_final_progress_checkpoints.py) failed: later work still saw only the pre-start file; completed runs were absent after a later evaluation/cancellation plus final-save failure; and no progress write existed at which a write failure could stop later evaluation. The corrected four tests passed, as did all 18 existing final-retention/atomic-write/CLI tests. [Failure and verification ledger](../evidence/final-progress-checkpoints-2026-12-11.json) records exact tested hashes and preserved evidence. These fixtures mock the review response, evaluator, runtime and GPU metadata; they never approve the real pending review or send a held-out/model request.

```bash
python -m unittest discover -s tests -p test_final_progress_checkpoints.py -v
python -m unittest discover -s tests -p test_final_report_retention.py -v
```

Reproduce the four pre-fix failures by copying only the progress test into a disposable checkout of the recorded revision. Do not replace files in a serving checkout or run the real final evaluator while review is pending. Existing source/review/model preflight, final decision criteria, output-path restrictions, owned cleanup and cancellation/error precedence remain unchanged.

This saves completed evaluation runs, not individual in-flight requests; an interrupted evaluator may return no partial run. Atomic file replacement and file flush are not a power-loss/directory-durability guarantee. A surviving checkpoint can lack later failure/cleanup details when final persistence fails, and no automatic inference resumption or replay is added. Use fresh private attempt paths and compare revision/time/phase; never treat old progress as a new final result. The original historical serving reports and gates are not backfilled. Independent label review/final inference, reliable GPU startup and private staging/enterprise acceptance remain pending.

## Strict JSON at direct quality CLI boundaries

`python -m rehearsal.quality_decision REPORT` and `python -m rehearsal.release_gate REPORT ...` now decode report bytes with the shared [strict reader](../rehearsal/evidence_json.py). Duplicate decoded object keys are invalid at every depth, including identical values and Unicode-escape aliases. `NaN`, positive/negative infinity and numeric overflow such as `1e999` are invalid even in unused metadata. Literal strings such as `"NaN"` remain valid JSON strings. Existing report/schema, quality and provenance checks still run after decoding; no threshold or frozen input changes.

Invalid decoding or an input-read/validation error exits **2**, writes a fixed diagnostic to stderr and emits no decision JSON. The error omits raw exception content, object keys and private input paths. Valid evidence retains existing allow/block semantics and exit codes. This error handling covers the post-argument-parsing evidence path; normal argument-parser usage errors are outside it.

At pre-fix source `3470e972ad907adef651a2f222f27a4d636834a0`, three command tests recorded **14 assertion failures**: six malformed variants per CLI were processed with exit 1 instead of rejected with exit 2, and two missing-file errors exposed a private fixture path. Both valid failing controls already returned block. This is acceptance of ambiguous/non-finite input and an error-message privacy defect, **not a demonstrated failing-candidate promotion or release bypass**. An earlier test-fixture selection recorded three setup errors because no failing development run existed; it was corrected to an exposed failing challenge trace before reproducing the parser defect. No original report was edited.

Four decoder tests cover finite/literal-string controls, nested/escaped duplicate keys, non-finite values and sanitised invalid inputs. Three subprocess tests exercise both CLIs using the retained failed-startup suite and an exposed challenge trace relabelled only inside a disposable protocol fixture. They make no model requests and approve no labels. [Machine-readable failure/verification ledger](../evidence/quality-json-boundary-2026-12-11.json) retains the pre-fix findings and exact tested source/test hashes.

```bash
python -m unittest discover -s tests -p test_evidence_json.py -v
python -m unittest discover -s tests -p test_quality_json_cli.py -v
python -m rehearsal.quality_decision evidence/workstation-attempt-02-report-2026-12-11.json
# Valid retained failure: exit 1 / block; invalid JSON: exit 2 / no decision JSON.
python -m rehearsal.workstation_audit
# Existing historical consistency audit: exit 1 / verified / block.
```

To reproduce the pre-fix result, copy only `test_quality_json_cli.py` into a disposable checkout of the recorded revision and run that test command. Do not replace files in a serving checkout. The actual held-out review stays pending and its corpus is never queried.

This change applies to the two direct CLI report decoders; in-memory `decision`/`assess` callers still receive Python objects and cannot reconstruct keys discarded by an earlier permissive decoder. The [paired error-analysis CLI](BILINGUAL-ERROR-ANALYSIS.md#strict-json-at-the-diagnostic-boundary) subsequently adopted the same reader with its separate diagnostic-only exit semantics. Internal contract loading and live gateway APIs are unchanged; other diagnostics retain their documented reader scope. The historical auditor already had its own strict reader. This is input consistency/privacy hardening, not evidence authentication, resource-bounded untrusted parsing, independent semantic review or intended-deployment policy enforcement. Older valid outputs and blocked decisions remain unchanged.

## Completion and finalization consistency

The offline `execution_completed` gate requires all three of `execution_status`, `evaluation_status` and `finalization_status` to be `completed`, `report_stage` to be `final-attempt`, and `finalization_failures` to be an explicitly present empty object. A `failure` or `active_evaluation` key blocks the gate even if its value is empty. Thus a completed top-level claim cannot override unfinished evaluation, failed cleanup or an incomplete checkpoint. The final runner already emits these fields; its successful mocked report is checked against the same gate.

At pre-fix source `e7fe237b02073a245dc80dee668f166a834ffed2`, three fabricated-metadata tests recorded 18 failure results across two test methods: the gate trusted the top-level status while accepting missing/contradictory finalization evidence. The positive execution-only fixture passed but lacked other provenance and could not authorise a release. [Regression tests](../tests/test_execution_envelope.py) cover missing phases, pending/failed states, malformed failure collections, stale active work and payload redaction. These are software checks, not new recovery observations or evidence that a real failed candidate was promoted.

The [versioned replay and software evidence](../evidence/execution-envelope-replay-2026-12-11.json) preserves hashes of the input and original decision, the new decision and the exact changed gate. On the retained December 11 GPU serving report, `execution_completed` changes from pass to fail because the report lacks the required final envelope. All other gate results and the overall block are unchanged. This does **not** mean its historical requests failed; its original serving/quality/restart measurements remain intact. The original report and original decision are not overwritten or backfilled. Current CLI replay can therefore differ from the dated original decision; inspect the compiler revision/digests and this recorded delta.

```bash
python -m unittest discover -s tests -p test_execution_envelope.py -v
python -m rehearsal.quality_decision evidence/workstation-serving-2026-12-11.json
```

Expected replay exit is 1 (block); invalid evidence returns 2. Reproduce the original guard failure in a disposable checkout of the pre-fix revision with the current regression test copied into `tests`; do not replace code in a serving checkout. A complete fabricated envelope passes only this metadata check and supplies no label approval, request authenticity, worker-identity verification, resource-cleanup proof or deployment enforcement. Quality thresholds, frozen inputs and independent held-out review remain unchanged; no final held-out or model requests are made by this replay.

## Held-out dataset copies and review identity

The evaluator recognises the fresh held-out corpus by its canonical path, exact content digest or declared dataset identifier. A copied file with identical bytes still requires independent review. A file declaring that held-out identity with different bytes fails before sampling; even formatting changes require returning to the exact frozen bytes or a separately documented corpus/review cycle. The review digest must also match the bytes already loaded for evaluation, preventing a later reference-file read from silently authorising different loaded content.

Previously, the direct evaluator checked only the canonical path. A temporary copy could reach sampling without review. At source `0fac979a7bab71956d5653f8532ff3b758d731d4`, synthetic tests reproduced two failures: an identical copy bypassed review and a changed copy retaining the held-out identifier reached the mocked request boundary. The canonical-path and exposed-data controls behaved as expected. These fixtures use **exposed development cases under a temporary synthetic identity**; no fresh held-out case was queried and the real pending review was never approved.

The [regression tests](../tests/test_heldout_dataset_identity.py) cover canonical/copy rejection while review is pending, changed-byte rejection even when a mocked reviewer would approve, an exposed-data positive control, and exact/mismatching review-digest controls. A matching mocked review authorises only the temporary fixture; it does not modify or validate the repository review. [Recorded software evidence](../evidence/heldout-dataset-identity-2026-12-11.json) retains the pre-fix failures separately from post-fix results.

```bash
python -m unittest discover -s tests -p test_heldout_dataset_identity.py -v
python -m unittest discover -s tests -v
python -m ruff check --target-version py311 --select E9,F63,F7,F82 platform_local rehearsal deploy tests
```

To reproduce the original failure, use a disposable checkout at the recorded pre-fix revision and copy the current regression test into its `tests` directory. The canonical/copy and changed-byte tests reach their deliberately failing mock request boundary; the exposed-data control passes. The additional review-digest test also fails on the old code. Do not run this by replacing code in a serving checkout.

This is an accidental-file-alias and evidence-consistency safeguard. It is not a security boundary against someone who can alter Python, rename and rewrite arbitrary corpus content, or bypass the evaluator. The canonical corpus reference must remain available even for exposed evaluation. File hashes and declared identities do not authenticate a reviewer, demonstrate semantic bilingual equivalence or enforce release policy in the deployed gateway. The final runner retains its earlier review-before-worker-start guard. Independent review, final held-out inference and staging acceptance remain pending; quality thresholds, prompts, frozen labels and candidate are unchanged.

## Before model startup

The final runner still requires approval of the exact 30-pair corpus and a clean checkout first. It then compares cached model/config/tokenizer file names, sizes and SHA-256 hashes against the [archived workstation baseline](../evidence/quality-serving-recovery.json). A changed, missing or additional relevant file blocks startup. No downloads occur. The baseline artifact's raw digest is recorded, and byte-preserving Git attributes keep that reference stable across platforms.

The selected vLLM environment's adjacent Python interpreter supplies Python, vLLM, torch and transformers versions using bounded metadata commands. A bounded NVIDIA inventory query records device names, driver and total MiB. The vLLM version and inventory must match the archived baseline before startup. A mismatch needs a separately documented comparison cycle; do not relabel another model or loosen the frozen quality policy to pass this run.

## After the run and during offline replay

Files are hashed again and runtime/hardware metadata is captured again. The decision requires these explicit gates, regardless of the suite's declared phase:

| Gate | Required evidence |
| --- | --- |
| `baseline_artifacts` | Exact original reference digest and matching before/after model/config/tokenizer manifests |
| `inference_settings` | Frozen settings plus seed 0, vLLM generation configuration and float16 execution; types checked |
| `baseline_runtime_hardware` | Captured vLLM version and device/driver/total-memory inventory match the archived baseline |
| `runtime_hardware_stability` | Nonempty Python/package/GPU metadata unchanged across the run |
| `execution_completed` | The full runner completed successfully |
| `label_review_capture` | Captured review matches the current validated approved manifest, and its review timestamp precedes or equals run start |
| `baseline_prompt_identity` | Current baseline prompt matches the single archived baseline digest and the run captures that exact archive reference |
| `generation_observations` | Complete required case inventory with consistent measured usage, frozen per-request settings, reserved/observed context bounds and supported finish reasons |

Missing or failed evidence blocks local quality acceptance. Failed startup is retained with no measured runs. Existing per-language quality, citation, abstention, completion, regression, prompt/dataset/revision, source-integrity and independent-review checks remain required. Post-run metadata-capture failures are retained by error type and leave gates failed. Metadata commands have 15-second timeouts. No raw environment variables, paths to credentials or device UUIDs are published.

Historical reports are not rewritten to add observations they never captured. Archived GPU replay still passes the exposed challenge (baseline EN 8/9, AR 5/9; candidate 9/9 each) and blocks overall release: independent held-out review is pending, and the old report lacks the newly required before/after provenance. These additional checks cannot retroactively turn old measurements into final acceptance.

## Held-out review metadata and capture binding

The shared guard used before final model startup and direct held-out evaluation now requires schema version 1 as an integer, the exact dataset digest, approved status, integer required/reviewed counts of 30, and nonblank textual reviewer/reference fields. A timezone-aware ISO timestamp must lie between corpus creation and the validation clock; future, naive and malformed timestamps fail. Nonfinite JSON metadata is invalid. This checks recorded metadata consistency; it cannot authenticate the reviewer or prove that human review occurred. Actual independent review is still required.

The offline decision additionally requires the suite's captured `label_review` to match the currently validated approved manifest semantically, including field types, and review time to precede or equal `started_at`. It records only a canonical semantic SHA-256 in the new gate, without repeating reviewer/reference values. Missing, changed or post-start review evidence blocks acceptance even if other gates pass. Whitespace/key order in the JSON file is irrelevant; changed field values or numeric types are not. Revoked/pending current review blocks replay. This is a local provenance check, not a signature, trusted timestamp, serving deployment enforcement or promotion authority.

The checked-in review remains pending. Frozen policy, candidate and dataset bytes are unchanged. Tests create clearly labelled approval fixtures only in temporary directories; no held-out model is called. They verify typed counts/identity, timestamp boundaries, missing/changed captures, revocation, and refusal before runtime construction, source queries or evaluator requests. A matching synthetic approval with no measurements still blocks the overall decision. Historical evidence is not backfilled with a review it never captured.

The [blocked historical replay](../evidence/quality-review-binding-replay.json) and [provenance](../evidence/quality-review-binding-replay.provenance.json) retain the raw input/report/current-review hashes and LF-normalized decision-source hash. This replay uses existing exposed synthetic GPU responses; it adds no model calls or held-out acceptance. Its challenge passes while held-out review, review capture and missing historical provenance keep overall release blocked.

## Retaining failed final attempts

The unchanged atomic writer is now shared as `rehearsal.report_store.write_report` with the [development failure-retention workflow](DEVELOPMENT-PLAN-PREFLIGHT.md#retaining-failed-development-attempts). The final runner still imports it as `write_report`; its review, preflight, failure and release-decision behavior is unchanged. Shared writer fault injection now patches `rehearsal.report_store.os`; the existing 18 final-report tests remain required.

After the review and initial source preflight succeed, the runner now retains constructor/startup/evaluation failures even when later cleanup, metadata capture, source fingerprinting or decision generation also fails. `failure` records the primary exception type and known step; `finalization_failures` records secondary failures by phase. Raw exception messages and tracebacks are excluded from the report and CLI failure summary. Completed corpus reports remain in `runs`; `active_evaluation` identifies an interrupted dataset/variant. An incomplete corpus does not acquire fabricated case counts or results.

`evaluation_status` describes the evaluation phase separately from `execution_status` for the full attempt. Cleanup failure after completed evaluation leaves the former completed and the latter failed. Observed cancellation is retained and propagated, including cancellation during cleanup after an earlier error. `finalization_status` describes the cleanup/evidence phase, not whether quality passed. Missing source fingerprint sets `source_unchanged=false`. Decision-generation errors retain an explicit blocking fallback. Any runner/finalization failure forces a blocking decision; no error can publish a local allowance.

Each report is serialized with finite JSON values, written to a unique temporary file in the destination directory, flushed and file-synced, then replaced with `os.replace`. Serialization, write/flush or replacement failure leaves any previous destination report intact; temporary-file cleanup is best effort. No parent directories are created. On persistence failure, the command returns nonzero; an old destination file is **not evidence of the current attempt**. Check its revision/time. Persistence errors preserve the original error as an exception cause where possible; cancellation remains cancellation. An error while stopping the owned runtime does not establish that it stopped successfully.

This covers caught failures and observed cancellation, not abrupt process kill, host loss, hangs, repeated hard interruption, filesystem corruption, network-filesystem semantics or a power-loss durability guarantee. Directory metadata is not explicitly synced. A pre-review or initial-source failure can still exit before creating a report. No broader process termination, retry, serving timeout, model setting or quality threshold changes. Private staging and the final held-out run remain pending.

Twelve software tests use temporary files and mocked runtimes/evaluations. They exercise successful but blocked finalization, constructor/preflight/cleanup errors, partial completed corpora, independent metadata/source/decision failures, cancellation and exception precedence, redaction, and old-file preservation after serialization/fsync/replace errors. These are software/fixture results, not GPU inference or independently accepted labels.

## Report destination preflight

After genuine review and clean-source preflight, the runner now saves an atomic **blocked pre-start checkpoint before runtime construction, model-file hashing or hardware queries**. It records the attempt revision/settings/review metadata, `report_stage=pre-start`, `execution_status=running`, `evaluation_status=not-started` and an empty `runs` list. Its blocking incomplete-run decision is not quality measurement or acceptance. A source fingerprint recheck must also pass before constructing the runtime.

A failed checkpoint save blocks startup even if later failure-report retention succeeds. Missing destination directories are not created. Output paths resolving inside this source checkout are rejected before writing, so a mistaken destination cannot overwrite the pinned inputs. This convenience check is not a security boundary against concurrent filesystem/path changes. The later final report uses `report_stage=final-attempt`, which means a finished attempt, not necessarily a passing one.

Use an existing directory **outside the checkout and a unique output filename for every attempt**. A successful initial save intentionally replaces any file at that output path with the new blocked checkpoint. A failed later save preserves that checkpoint, rather than the previous attempt's report. If the first save fails, any older file remains unchanged. Check revision, stage and command status; neither a running checkpoint nor an older report can satisfy release acceptance.

This demonstrates current writability/atomic replacement only. It reserves no disk space, predicts no final report size and cannot guarantee a later save after disk consumption, permission changes or host failure. It adds no startup retry, model call or held-out authorization. Five added temporary-file/mocked-runtime cases cover pre-construction persistence, flush failure, source drift, source-tree refusal and a missing parent. Existing cancellation and late-save tests now verify that the blocked checkpoint survives failure. The real review, frozen policy/candidate/datasets and pending final inference are unchanged.

## Per-request generation observations

The tracker now snapshots requested max tokens, temperature, top-p and context limit alongside the existing tokenizer count, upstream usage and finish reason. Usage is copied so later request mutation cannot rewrite an observation. It adds no model/tokenizer request and changes no inference values; the final runner explicitly supplies the frozen context limit.

The offline `generation_observations` gate checks the complete baseline/candidate matrix for the challenge and final held-out corpus: four runs and 156 case observations. Case IDs/languages must match the frozen inventories without duplicates. Token counts must be nonnegative integers (not booleans/floats); upstream prompt count must equal the tokenizer observation; total must equal prompt plus completion; output must stay within 16 and prompt plus the reserved 16 must stay within context 1,024. Per-request max/context limits match frozen integers; temperature/top-p must be finite equivalent numeric values (0 and 0.0 are equivalent here). Existing strict declared-suite settings checks remain unchanged.

Supported finish reasons are `stop` and `length`, consistent with the serving API. A `length` finish is counted and reported separately, **not automatically turned into a new stop-only quality failure**. All existing request-completion, exact-match, citation, abstention and regression rules still apply. No quality threshold is lowered or newly agreed semantic criterion invented.

Profiles report expected/seen/valid/invalid counts, fixed invalid-reason categories, finish counts and maximum prompt/completion tokens by dataset, variant and language. Maxima and finish counts use valid observations only; null maxima and zero valid finish counts mean unavailable telemetry, not proof that truncation never occurred. Other exposed development cohorts are explicitly ignored by this final-comparison gate. Missing or corrupt metadata fails the gate without echoing raw prompts, outputs, settings values or exception messages into the aggregate diagnostics.

The historical GPU suite has no generation rows. Its [new replay](../evidence/quality-generation-replay.json) and [checksums](../evidence/quality-generation-replay.provenance.json) therefore remain blocked: only the two exposed challenge runs belong to this required matrix, their 36 rows lack generation metadata, and both held-out runs remain missing. Older replay snapshots stay untouched. No counts, settings, token usage or finish reasons are backfilled. Tests fabricate metadata only; they do not query models or create held-out responses.

This checks consistency with recorded observations, not authenticity, tokenizer correctness, semantic quality, physical hardware identity or a worker's actual compliance with its declarations. Model/artifact/runtime/source/review checks remain independently required, and the frozen quality criteria and real pending review are unchanged.

## Comparison baseline prompt identity

The frozen candidate guard already checks its prompt digest. The final runner now also requires the comparison baseline's current prompt to match the original workstation archive before Git/fingerprint queries, checkpoint writing or runtime construction, after the independent-review guard. All three original `task-routed` reports agree on SHA-256 `0d90f2be2e35f4806b277280b37dff85116212d0864e1fe141033fbc9c690c36`; the current baseline matches it. No prompt text or frozen file is changed.

Missing, malformed or disagreeing archived baseline digests fail closed. The run captures the archive path/raw SHA-256, original measured Git revision, variant, digest and report count. Offline `baseline_prompt_identity` requires current prompt agreement plus a semantically identical captured reference, including field types. A changed archive invalidates an old capture even if the prompt digest is still equal. Phase labels cannot omit this gate.

The original suite contains the prompt digest but predates this explicit startup-reference capture. The [new replay](../evidence/quality-baseline-prompt-replay.json) therefore reports current prompt agreement but missing capture and remains blocked; the [provenance](../evidence/quality-baseline-prompt-replay.provenance.json) keeps the input/report/source hashes. This does not claim an observed baseline drift, invalidate the exposed scores or invent a capture for an older run. Earlier replays remain untouched.

A different baseline needs a separately versioned comparison cycle with matched evidence, rather than edits to old archive metadata to force a pass. Hashes and metadata agreement cannot authenticate the original measurement or stop a malicious author from fabricating consistent input. This guard prevents silent baseline drift within the declared workflow; all model, generation, source, review and semantic-quality gates remain independently required. The real review and final inference stay pending.

Six temporary/in-memory tests check current agreement, changed-baseline refusal before any runtime/output/source query, malformed/conflicting references, capture field types, archive-byte drift and historical replay behavior. They do not change repository prompts, approve real labels or call models.

## Source checkout binding

Final-run Git status, revision and all three source fingerprints now explicitly use the checkout containing the runner. Previously those commands inherited the launch directory, which could identify another repository while importing this project's evaluator. Launching from an unrelated directory can no longer substitute that directory's clean status, revision or source bytes. Fingerprints resolve both the Git inventory and file reads against the same explicit root; the shared helper retains its current-directory default for existing local rehearsal callers.

Two disposable Git tests verify tracked/new source bytes from an unrelated launch directory, immunity to unrelated file changes, detection of actual source changes, default-call compatibility and refusal of a missing explicit root. A mocked final-run test verifies both Git queries and all three fingerprints use the runner root. No model, genuine review approval or held-out response is used. This binds a local checkout, not authenticated source origin; Git environment overrides, malicious imports, transient changes that revert between snapshots and concurrent filesystem changes remain outside this check. Relative model/work/output paths still follow the caller's directory; use absolute paths for reproducibility. Existing archived scores and decisions are unchanged.

## Reproduce software checks

```bash
python -m unittest discover -s tests -p 'test_workstation*.py' -v
python -m unittest discover -s tests -p test_label_review_contract.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_generation_provenance.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_baseline_prompt_identity.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_final_report_retention.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_source_fingerprint_root.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1: archived replay is blocked; no model inference occurs.
```

Tests use synthetic files and mocked metadata/processes. They check altered/missing tokenizers, reference/output drift, settings types, runtime changes, metadata command bounds, phase-label bypass and a failed artifact preflight that never starts the model. The pending-review startup test still runs. The initial new startup test failed because its subprocess mock also intercepted source fingerprinting; correcting the test mock resolved it without changing runtime behavior.

A read-only metadata check on 7 December observed Python 3.12.16, vLLM 0.34.0, torch 2.14.0+cu132 and transformers 5.22.2; NVIDIA inventory was RTX 3080, driver 610.88, total 10,240 MiB. This check did not load weights, start vLLM, send inference or measure serving performance. Nineteen focused software tests passed. Local full-suite checks and revision-specific GitHub results are tracked in [PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

## Limits and next acceptance

Matching local hashes proves equality with the recorded baseline, not independent model origin or a signature. The baseline did not record all Python/torch/transformers versions, so their historical equality cannot be established; new runs capture stability going forward. GPU name/driver/memory do not uniquely identify a physical board or establish free capacity, isolation, CUDA libraries, kernel determinism or production performance. Changes during execution that revert before the second snapshot are not detected. These checks do not authenticate evidence or enforce the frozen policy in the serving gateway.

Use the [existing future-only final-run commands](QUALITY-EXPERIMENT-2026-12-07.md#reproduce) only after actual review and authorization to resume the pending run. No production, enterprise or private staging acceptance is claimed. [Staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance) remain open.
