# Exposed-data development plan preflight

Development hardware capture now uses the [bounded pre-start metadata helper](SERVING-SOURCE-PREFLIGHT.md#bounded-pre-start-metadata): a 15-second query timeout with raw stderr suppressed. A timeout retains the failed `hardware-capture` phase before model construction. The tests use mocked metadata and disposable CPU helpers; they add no bilingual quality or GPU recovery results.

Development comparisons must select known prompt variants and exposed corpora before allocating a GPU runtime. Previously the direct `development(args)` entry point checked datasets inside its evaluation loop, after metadata queries, model hashing and startup. CLI dataset choices already excluded the fresh corpus, but direct callers did not receive the same early refusal. Repeated CLI selections could also produce duplicate dataset/variant rows that the offline comparison rejects as ambiguous.

The runner now validates the complete plan before reading policy/source metadata, querying hardware, constructing the runtime or writing a report. Variants and datasets must be nonempty lists or tuples containing unique known names. Dataset choices remain `bilingual-v1`, `bilingual-holdout-v1` and `bilingual-workstation-challenge-v1`; the old holdout is exposed regression data. Fresh `bilingual-heldout-v2` remains excluded even when preceded by an allowed corpus. Unknown/malformed selections fail with a fixed message without echoing their values.

The accepted plan is copied to tuples, preserving requested order. Later mutation of the caller's lists cannot change which datasets or variants the evaluation loop selects. This is a plan snapshot, not an exclusive lock on mutable files or the prompt registry. Existing inference settings, quality thresholds, iteration order for valid inputs and final-review requirements are unchanged. No new evaluation, independent review or staging acceptance is established.

## Development source attribution

Development policy reads, Git revision and both source fingerprints now explicitly use the checkout containing the runner, consistent with the final runner. Previously they inherited the launch directory while datasets were loaded from the evaluator checkout. A launch directory containing an `evaluation/workstation-quality-policy-v1.json` could therefore supply unrelated policy bytes and source attribution. The complete-plan guard still runs first.

Two additional tests use real disposable Git inventories and commits, a separate launch directory with an invalid decoy policy, and mocked runtime/evaluation/hardware responses. Both failed before the fix by reading that decoy. Afterward the retained report matches the intended policy hash, source revision and byte fingerprint. A changed source file during mocked evaluation sets `source_unchanged=false` even though the launch directory is unchanged. Runtime start/stop here are mocks, not serving/recovery evidence; the empty mocked case lists do not represent quality samples.

Relative model/work/output paths still resolve from the launch directory; use absolute paths for repeatable invocation. Development permits an uncommitted checkout and fingerprints its bytes, unlike the final runner's clean-checkout requirement. This change does not authenticate Git/source origin, neutralize Git environment overrides, lock files or detect transient changes that revert between snapshots. Original measured reports are not rewritten or declared incorrectly attributed; this demonstrates a launch-path defect using fixtures, not an observed error in the archived GPU run.

## Retaining failed development attempts

Previously a cleanup exception could replace the original startup/evaluation error and stop report writing entirely. Reports also included raw exception messages. A mocked startup-plus-cleanup reproduction first failed with the cleanup error masking the startup failure. The runner now retains the original type and known step as `failure`, and secondary cleanup/fingerprint failures separately as `finalization_failures`. No raw exception messages or traceback are written to the report or failure CLI summary. The original error is propagated unless observed cancellation takes precedence. An unsuccessful stop is not proof the process exited.

After plan/output validation and initial policy/Git/fingerprint reads, a finite atomic pre-start checkpoint is saved before hardware queries, runtime construction or model hashing. A source recheck must then pass. The checkpoint has no measured runs and confers no quality acceptance. Completed cohort reports are retained incrementally; an interrupted cohort is identified by `active_evaluation`, without invented partial case results. `evaluation_status`, `execution_status` and `finalization_status` describe separate phases, so cleanup failure after completed evaluation cannot masquerade as inference failure or a successful full attempt. The attempt gains a finish timestamp and `report_stage=final-attempt`, which does not mean it passed quality.

Both development and final runners now use the same `rehearsal.report_store.write_report` implementation, extracted without changing the final writer's behavior: serialize finite JSON, write a temporary file in the destination directory, flush/file-sync and atomically replace. Serialization/flush/replacement failure preserves the destination present at that moment; temporary cleanup is best effort. Final-save failure chains earlier errors, while cancellation remains cancellation. The CLI exits 2 for blocked/failed attempts and 130 for cancellation; its existing exit 1 for a completed attempt with source drift remains. Development is never final acceptance.

Use a unique output filename in an existing directory outside the source checkout. Source-tree output is rejected before policy/source reads to avoid overwriting pinned inputs. No parent directories are created. A successful first save replaces any older file with the current pre-start checkpoint; a failed later save may leave that checkpoint or the latest completed-cohort checkpoint. If every save fails, an older file may remain. Check revision, time, stage and command status; old or running files do not demonstrate a completed attempt. Initial plan/output/policy/Git/fingerprint failures can still exit before any report exists.

Fourteen failure-injection/CLI tests cover pre-start persistence, constructor/hardware/startup failure, partial cohorts, source drift, cleanup/fingerprint failures, cancellation/exception precedence, type-only failure summaries, refused source output and failed saves. The existing 18 final-report tests still cover shared finite serialization, failed file-sync/replacement, cancellation and old-file preservation. These are temporary-file/mocked software checks; no model, GPU or fresh held-out inference is used. This is not a power-loss, hard-kill, repeated-interruption, disk-reservation or filesystem-race guarantee; directory metadata is not explicitly synced. Existing services are not stopped by these tests.

## Reproduce without a model

```bash
python -W error::RuntimeWarning -m unittest discover -s tests -p test_development_plan.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_development_source.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_development_retention.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_final_report_retention.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1 / block for archived replay; held-out review remains pending.
```

Two software tests cover valid order, copied inputs and compatibility with old exposed-holdout selection, plus 14 invalid plans (including mixed exposed/fresh selections). The invalid-plan test calls the actual async entry point and verifies no input reads, source/hardware subprocess, runtime, artifact hashing, evaluator, gateway construction or output write occurs. These are mocked software checks, not GPU measurements or fresh held-out model responses.

Invalid plan preflight exits before a development report exists. Use the separately guarded final runner only after actual independent review and authorization to resume it. Frozen policy, candidate, dataset and pending-review bytes remain unchanged. [Quality experiment](QUALITY-EXPERIMENT-2026-12-07.md) · [Final-run evidence controls](FINAL-QUALITY-PROVENANCE.md) · [Pending private staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).
