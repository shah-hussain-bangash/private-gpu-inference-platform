# Serving evidence source attribution

The workstation serving/load/restart runner now binds Git clean status, revision and both source fingerprints to the checkout containing its code. Previously those commands inherited the launch directory, while the frozen contract and datasets came from the runner checkout. A clean unrelated directory could hide modified serving source, and an unrelated dirty directory could refuse an otherwise clean run or supply the wrong identity.

The dirty-source check also precedes runtime construction, hardware/version queries and model hashing. This keeps the existing clean-source requirement attached to the code being tested. Existing model/settings, workload order, profile sizes, timeouts, restart objectives and release thresholds are unchanged. Development, final and serving runners now all supply an explicit source root to the shared fingerprint helper.

## Reproduce without serving or a model

```bash
python -W error::RuntimeWarning -m unittest discover -s tests -p test_serving_source.py -v
python -m rehearsal.quality_decision evidence/quality-serving-recovery.json
# Expected exit 1 / block; no held-out model inference occurs.
```

Three tests create disposable Git repositories and launch from an unrelated checkout. The initial before-fix reproduction produced one failed assertion and two missing-report errors: the wrong checkout supplied the clean/dirty decision. After the fix, clean intended source proceeds past unrelated dirty files to a controlled mocked startup refusal; its saved report has the intended revision and fingerprint. Dirty intended source is rejected even from a clean launch directory, before runtime construction, metadata or output. Actual source mutation during mocked startup is detected by the final fingerprint. The fixtures use distinct revisions to verify attribution explicitly.

Hardware/version responses, model hashing and runtime startup/cleanup are mocked. Every retained fixture report has no quality runs, load profiles or recovery trials. No model, GPU, serving gateway or restart is run; these are software checks, not performance/recovery observations. Original GPU reports are unchanged, and this does not claim an observed attribution error in the archived real-model measurement.

## Limits and operator use

Use absolute model/work/output paths and a fresh owned-runtime work directory. Relative arguments still resolve from the launch directory. The clean-source/fingerprint check does not authenticate Git origin, neutralize Git environment overrides, lock the checkout or detect changes that revert between snapshots. Output/cache paths must still be kept outside source by the operator for this runner; it does not yet enforce the development/final output-path guard.

This change does not extend development/final atomic checkpoints or failure-retention semantics to serving. Initial metadata/constructor failures can precede a report; cleanup or fingerprint errors can still prevent its final save, and serving still records raw failure messages. Review/sanitise those reports before sharing. These limitations remain open rather than being hidden by the source fix. A dirty-source refusal is not a quality failure or a measured service outage.

Independent held-out review/final inference and private staging remain pending. [Original serving/restart scope](QUALITY-EXPERIMENT-2026-12-07.md#serving-and-recovery) · [Evidence index](EVIDENCE-INDEX.md) · [Owned-runtime lifecycle limits](OWNED-RUNTIME-LIFECYCLE.md) · [Staging prerequisites](PRODUCTION-READINESS.md#pending-private-staging-acceptance).
