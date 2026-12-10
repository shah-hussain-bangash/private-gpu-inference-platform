# Exposed-data development plan preflight

Development comparisons must select known prompt variants and exposed corpora before allocating a GPU runtime. Previously the direct `development(args)` entry point checked datasets inside its evaluation loop, after metadata queries, model hashing and startup. CLI dataset choices already excluded the fresh corpus, but direct callers did not receive the same early refusal. Repeated CLI selections could also produce duplicate dataset/variant rows that the offline comparison rejects as ambiguous.

The runner now validates the complete plan before reading policy/source metadata, querying hardware, constructing the runtime or writing a report. Variants and datasets must be nonempty lists or tuples containing unique known names. Dataset choices remain `bilingual-v1`, `bilingual-holdout-v1` and `bilingual-workstation-challenge-v1`; the old holdout is exposed regression data. Fresh `bilingual-heldout-v2` remains excluded even when preceded by an allowed corpus. Unknown/malformed selections fail with a fixed message without echoing their values.

The accepted plan is copied to tuples, preserving requested order. Later mutation of the caller's lists cannot change which datasets or variants the evaluation loop selects. This is a plan snapshot, not an exclusive lock on mutable files or the prompt registry. Existing inference settings, quality thresholds, iteration order for valid inputs and final-review requirements are unchanged. No new evaluation, independent review or staging acceptance is established.

## Development source attribution

Development policy reads, Git revision and both source fingerprints now explicitly use the checkout containing the runner, consistent with the final runner. Previously they inherited the launch directory while datasets were loaded from the evaluator checkout. A launch directory containing an `evaluation/workstation-quality-policy-v1.json` could therefore supply unrelated policy bytes and source attribution. The complete-plan guard still runs first.

Two additional tests use real disposable Git inventories and commits, a separate launch directory with an invalid decoy policy, and mocked runtime/evaluation/hardware responses. Both failed before the fix by reading that decoy. Afterward the retained report matches the intended policy hash, source revision and byte fingerprint. A changed source file during mocked evaluation sets `source_unchanged=false` even though the launch directory is unchanged. Runtime start/stop here are mocks, not serving/recovery evidence; the empty mocked case lists do not represent quality samples.

Relative model/work/output paths still resolve from the launch directory; use absolute paths for repeatable invocation. Development permits an uncommitted checkout and fingerprints its bytes, unlike the final runner's clean-checkout requirement. This change does not authenticate Git/source origin, neutralize Git environment overrides, lock files or detect transient changes that revert between snapshots. It does not repair cleanup or report-persistence failures. Original measured reports are not rewritten or declared incorrectly attributed; this demonstrates a launch-path defect using fixtures, not an observed error in the archived GPU run.

## Reproduce without a model

```bash
python -W error::RuntimeWarning -m unittest discover -s tests -p test_development_plan.py -v
python -W error::RuntimeWarning -m unittest discover -s tests -p test_development_source.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1 / block for archived replay; held-out review remains pending.
```

Two software tests cover valid order, copied inputs and compatibility with old exposed-holdout selection, plus 14 invalid plans (including mixed exposed/fresh selections). The invalid-plan test calls the actual async entry point and verifies no input reads, source/hardware subprocess, runtime, artifact hashing, evaluator, gateway construction or output write occurs. These are mocked software checks, not GPU measurements or fresh held-out model responses.

Invalid preflight exits before a development report exists. This change does not make development reports crash-durable or resolve their existing cleanup/report-retention limitations. Use the separately guarded final runner only after actual independent review and authorization to resume it. Frozen policy, candidate, dataset and pending-review bytes remain unchanged. [Quality experiment](QUALITY-EXPERIMENT-2026-12-07.md) · [Final-run evidence controls](FINAL-QUALITY-PROVENANCE.md) · [Pending private staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).
