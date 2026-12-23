# Application workload failure accounting

The synthetic application workload collector previously aborted its batch on transport failure or malformed JSON/result types. It could lose the report and never attempt later cases. Ordinary JSON parsing also accepted duplicate keys and nonfinite values. These weaknesses are distinct from the previously corrected streaming sampler.

The collector now retains each case position, language, category, HTTP status when available, correlation receipt when available and a boolean match result. Outcomes are `completed`, `http_error`, `invalid_response` or `transport_error`. Each case is attempted once; failures do not trigger request retries. The remaining finite dataset continues under the existing client timeouts. Prompts, expected/observed answer text, bodies and exception messages are not copied into the report. Duplicate/nonfinite JSON, nonobject payloads and nonstring results are invalid responses.

Reports now include attempted/completed counts and outcome totals. A structurally valid wrong string answer counts as completed but incorrect. A transport failure has no invented HTTP status. Release-cycle scoring accepts that explicitly failed record, retains its denominator and excludes it from completions; malformed-HTTP-200 responses cannot pass merely because other answers satisfy a low quality floor. Contradictory status/outcome/match claims remain invalid. Legacy rows without an explicit outcome remain compatible with their existing HTTP semantics.

An incomplete baseline blocks before release actions. The existing post-promotion failure/rollback path remains separate. The standalone workload command prints the retained failed report and exits 1; invalid setup still exits 2. External cancellation propagates immediately and does not continue the batch. **No cancellation journal is added:** a cancelled/interrupted process still does not publish a completed batch report. No global batch deadline, raw-output provenance or complete frozen-case-coverage attestation is claimed.

## Verification and reproduction

Ten new methods replayed against both exact parent collector and cycle modules at `a3115d386d0bc201100e1d12b7d2c98007aa5f94`: **10 tests / 0.048 seconds**, eight nonpassing methods, **seven assertion failures and eight errors across subcases**. Many old errors were the very batch abort being tested; they are synthetic collection failures, not model quality results. The initial discovery is retained separately in private logs.

Candidate local selection: **38 tests / 1.675 seconds / one skip** (no isolated PostgreSQL service configured), Windows Python 3.14.8. Six explicitly authored cases, HTTP mock transport and mocked release actions exercise transport/HTTP/parser failures, duplicate/nonfinite JSON, wrong answers, valid controls, cancellation, CLI report retention and baseline blocking. No real endpoint, model, held-out dataset, serving process or private staging was used.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_workload_failure_accounting test_quality_cycle_inputs test_quality_rollback_confirmation test_enterprise_staging
python -m rehearsal.documentation_links
```

[Source/input provenance](../evidence/workload-failure-provenance-2026-12-17.json) verifies **174 prior artifacts** and protected inputs. [Parent CI](../evidence/quality-rollback-ci-49781290196.json) validates the preceding source, not this implementation. Current source/merge, CI conclusions and skips are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No new model quality, load, recovery-time, GPU-memory or cost measurements were made. No inference/GPU/WSL startup, existing service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. Frozen criteria, labels, datasets and model/prompt identities are unchanged. Independent review remains 0/30, final inference paused and overall release blocked. Historical Arabic abstention regression, startup/network failures and [staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
