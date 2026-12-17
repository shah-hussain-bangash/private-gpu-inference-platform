# Capture markers constrain offline audit claims

At source `756a35ef599548da7c6d7efea9fac14ac5d634a1`, both isolated correlation and replacement audits ignored `capture-errors.txt`. Replaying otherwise complete authored fixtures with this marker returned `passed: true` in both parent compilers. The marker describes diagnostic collection, not an inference outcome; ignoring it allowed a passed audit despite an explicit capture failure. No model promotion bypass or network cause is inferred.

## Changed behavior

The isolated audit and each stable/candidate/rollback replacement stage now require known `capture-errors.txt` and `capture-pending.txt` markers to be absent. A regular marker, even empty, makes the corresponding check false and the audit CLI return **1**. Marker bytes are bounded and SHA-256-bound to the input digest map; contents are not exported. Directory/symlink/oversized/unreadable marker input fails with sanitized CLI **2**. Request, language, checkpoint, identity and quality gates remain unchanged. The failing synthetic candidate still blocks for its original Arabic answer error even when its diagnostic audit is otherwise consistent.

The collector exclusively creates `capture-pending.txt` after its existing owned-cluster/loopback checks and before reading counters, phases or traces. A preexisting pending marker is refused without overwrite. Normal completion removes only this owned sentinel; per-command errors, pod cap and hard deadline leave it behind. The previously added error marker also remains. Thus a group killed before it can write a final error status still leaves an incomplete-capture signal. These markers are not fsynced crash/power-loss durability, distributed locks or arbitrary-process ownership proof. They do not mark attempts killed before sentinel creation, authenticate collected evidence or prevent an operator from changing files.

Legacy snapshots without either marker remain compatible. New checks say only that no known marker was observed; absence does not prove a complete or uninterrupted legacy collector. Global `correlation-final` captures are separate from the stage-specific audit folders. Audit decisions inspect their own isolated/replacement input folders; no unrelated final marker is used to rewrite a successful earlier stage. CLI **0** remains a scoped diagnostic-consistency result, not quality release, timeout repair or private staging acceptance.

## Local verification and reproduction

Windows Python 3.14.8: **50 tests / 1.161 s / 17 skips**. Eight new methods: six run locally, a POSIX symlink test and one collector lifecycle method await Linux CI. Existing POSIX process/collector checks remain skipped on Windows. Native Git Bash syntax check passed; no WSL startup. Two parent reproductions returned passed with an error marker; the current compiler returns failed for the same authored data.

Tests cover complete joined traces plus error/pending markers (including empty), every replacement stage, digest binding without content export, legacy absence, malformed/oversized/symlink markers and sanitized CLI exits. Existing process tests now assert the sentinel is absent on success and retained after hard timeout or failed read. A new owned shell test verifies a prior pending capture is refused without overwriting it. These are authored metadata and command fixtures, not Kubernetes/model recovery measurements.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_capture_marker_audits test_correlation_audit test_replacement_audit test_correlation_json_integrity test_correlation_capture_bounds test_switchback_failure_evidence test_replacement_capture
python -m rehearsal.documentation_links
```

The first combined local run found one historical exact-output assertion lacking the two new true marker checks (50 tests / 1.258 s / 17 skips, one failure). Its expected comparison now adds only those checks; every historical value and the original blocking result remain exact. No archive or stored result was rewritten. Existing [network timeout evidence](SWITCHBACK-FAILURE-CAPTURE.md), [deadline failures/corrections](CORRELATION-CAPTURE-BOUNDS.md) and protected inputs remain.

[Provenance](../evidence/capture-marker-provenance-2026-12-17.json) binds source, unchanged inputs and 204 prior artifacts. [Prior CI](../evidence/correlation-bounds-ci-50015769589.json) belongs to source `756a35e`, not this source. Current-source/merge CI results and all skips are recorded in [draft PR 19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Linux shell tests and actual Kubernetes integration remain distinct; a new passing rehearsal cannot demonstrate an actual failure-triggered capture or repair the original timeout.

No new GPU quality/load/memory/recovery/cost evidence or model/WSL startup. Frozen policy, candidate and labels unchanged. Independent review **0/30**, final held-out inference **paused**, overall release **blocked**. Existing services/settings/credentials/original database/shared state preserved. No paid provisioning, external deployment or merge. [Staging and enterprise dependencies](ACCEPTANCE-HANDOFF.md) remain open.
