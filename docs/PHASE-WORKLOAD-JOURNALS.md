# Optional release-cycle workload phase journals

The cycle command now accepts `--journal-directory` for one new local directory outside the checkout, under an existing parent. Existing directories, missing parents and checkout destinations are refused; no prior evidence is resumed, overwritten or deleted. Without this option, no phase directory is created. Parent source `d06107e3aeee07d5141019025c819dc89c7775b8` provided standalone journals and their inspector but no release-cycle phase integration.

With an inactive candidate, baseline collection uses `baseline.jsonl`; post-promotion collection uses `post-promotion.jsonl`. Observation-only runs use `observation.jsonl`. Each file uses the existing sanitized writer with an independent run ID and source/dataset declarations. The directory and fixed filenames associate phases locally; they are not a signed trial manifest or remote-state attestation. Public results do not include local output paths or journal I/O exception text.

The baseline must return valid evidence, including successful journal persistence when selected, before validation or promotion actions. An ordinary post-promotion journal I/O failure is treated as unavailable probe evidence and enters the existing generation-guarded rollback/confirmation path. No request or mutation is retried. Even a complete-looking journal terminal cannot prove its final fsync succeeded; the release result remains failed when the writer raised. Wrong-answer records remain incorrect and trigger rollback under the existing criteria.

External cancellation still propagates. Baseline cancellation stops before release actions. Post-probe cancellation retains the available phase records but does not initiate a new rollback mutation. Inspect controller state/history before intervention. Journals cover workload collection, not validation, promotion or rollback API calls: cancellation or a lost response during a control action can leave mutation state uncertain. A missing post-promotion file does **not** prove promotion never happened. An empty directory likewise proves no remote state.

## Use and prerequisites

Choose a new run-directory name under an existing restricted local parent outside the source tree. Directory creation is exclusive; platform/parent access controls and storage durability still need separate verification. For WSL-incident evidence use appropriate Windows-backed storage and validate it separately. No model/WSL startup prerequisites are bypassed by this option.

Observation-only example for an already authorized synthetic fixture, not executed against a live endpoint in this change:

```powershell
python -m rehearsal.quality_cycle --origin http://127.0.0.1:8000 --fixture --minimum-en 1 --minimum-ar 1 --journal-directory C:/approved-evidence/new-cycle
```

The existing candidate option selects the validation/promotion workflow and requires its existing independent operator credential; this change does not create or alter credentials. Direct callers can pass `journal_directory=...` to `release`. Use the [read-only inspector](WORKLOAD-JOURNAL-INSPECTION.md) with expected identities from the intended capture metadata for each phase file. Structural collection completion is not a quality pass, authentication, remote receipt, accepted rollback or power-loss durability. No automatic resume, repair, global batch deadline or full-service recovery is added.

## Verification

Twelve new methods use owned temporary directories, authored two-case samples, HTTP mock transport and mocked control responses. They cover distinct inspectable phases, baseline/post cancellation, baseline/post header/terminal persistence failures, wrong answers, destination refusal, default behavior and both command branches. A terminal-write-failure case deliberately yields a complete-looking file while the cycle still fails and requests confirmed rollback; this demonstrates why inspector exit 0 is not approval.

Final expanded local selection: **74 tests / 3.209 seconds / one skip** (no isolated PostgreSQL service configured), Windows Python 3.14.8. The earlier compatibility selection passed 40 / 2.184 seconds / one skip. No parent replay failure count is claimed for this new option. No real endpoint, model, held-out dataset, serving process or actual release transition was used for the new methods. Existing in-process gateway fixture checks remain separate software evidence.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_quality_phase_journals test_workload_journal_inspection test_workload_journal test_workload_failure_accounting test_quality_cycle_inputs test_quality_rollback_confirmation test_enterprise_staging
python -m rehearsal.documentation_links
```

[Provenance](../evidence/phase-journal-provenance-2026-12-17.json) verifies **180 prior artifacts** and protected inputs. [Parent CI](../evidence/journal-inspection-ci-49985839657.json) belongs to the preceding source. Current source/merge, CI conclusions and skips are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19).

No inference/GPU/WSL startup, existing service/private-setting/credential/shared-state change, provisioning, deployment or merge occurred. No new model quality, load, recovery-time, GPU-memory or cost measurements were made. Frozen criteria, labels, datasets and model/prompt identities are unchanged. Review remains 0/30, final inference paused and overall release blocked. Historical failures, abrupt-kill/power-loss durability and [staging/enterprise acceptance dependencies](ACCEPTANCE-HANDOFF.md) remain open.
