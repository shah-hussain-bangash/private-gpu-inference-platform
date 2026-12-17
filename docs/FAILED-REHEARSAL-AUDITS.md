# Retain audits after a failed rehearsal

The CPU run [49733447519](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/49733447519) stopped at the post-retirement release gate before its three trailing offline audits ran. Their original inputs were available, but the shell's failure handling skipped those audit commands. The failed gate was correctly blocking; the missing audit reports were an evidence-collection gap.

The workflow now gives isolated correlation, replacement correlation and strict promotion traffic their own steps with `if: ${{ !cancelled() }}`. Each audit therefore runs after a rehearsal/earlier-audit failure, writes its own JSON and retains its nonzero exit. There is no `continue-on-error`, request retry or replay of live traffic. The original rehearsal step remains failed. Missing/incomplete inputs produce existing sanitized blocking/invalid reports. Cancellation is deliberately excluded; this does not promise evidence after runner loss or abrupt cancellation.

## Retained failure and offline replay

Source `c5e2443989fd07027913b0dd5a36e5481c4334a4`, tested merge `44ca196908c4cd74bef7adca2598e36d7bbf36ac`: engineering/PostgreSQL CI passed; CPU unit suite passed 801 tests with seven skips, then the retirement gate blocked on an Arabic extraction ConnectTimeout (5005.4221 ms, before headers). English completed/matched 12/12; Arabic 11/12. The separate continuous caller completed 395/396 requests, 197/198 correct pairs, with an English ConnectTimeout (1001.691 ms) after switchback. All completed outputs were correct. No cause or connection repair is established.

The [safe selected archive](../evidence/kubernetes-retirement-failure-49733447519.zip) contains exactly the original caller JSON, matching checkpoint JSONL and retirement report. SHA-256 `567839c9e744385f8e3d84787502215de18d2f6f54cb24dd9c77708fb8788bc1`. The original full artifact (16969049314), SHA-256 `c8ffcd6d3715f3c1ccccb5302be0ea00bb7817ba27b92ed61390515d92257fd1`, stays private. Selected files contain synthetic case IDs, receipts/outcomes/timing and diagnostics; no prompts, answer text, addresses or credentials.

Offline strict traffic replay returns [exit 1 / block](../evidence/promotion-traffic-block-49733447519.json), with only `all_requests_complete` false. Retirement replay returns [exit 1 / block](../evidence/retirement-gate-block-49733447519.json), matching the original gate except the CLI's additional input-file digest. Two new regression methods preserve these original blocks. They do not attempt a network fix or rescore actual model outputs.

The full original artifact produced three reports offline: isolated audit exit 0, replacement audit exit 0, traffic gate exit 1. A partial-input control also produced all three reports: isolated/replacement exit 2 (invalid/unavailable input), traffic exit 1 (observed block). No audit failure prevented subsequent reports. These local commands validate offline CLI behavior; GitHub's separate-step failure scheduling remains a CI control, not an emulation of the Actions engine.

## Reproduce

Extract the selected ZIP into a fresh private directory, preserving its two fixed subpaths. It contains the already exposed legacy `bilingual-holdout-v1` fixture, not the fresh pending `bilingual-heldout-v2` set.

```powershell
$env:PYTHONPATH='tests'
python -m unittest test_failed_admission_evidence test_promotion_traffic_gate test_correlation_audit test_replacement_audit test_correlation_json_integrity
python -m rehearsal.promotion_traffic_gate <selected-directory>
# Expected exit 1; no requests are sent.
```

The selected archive omits isolated/replacement inputs; those two CLI audits return exit 2 when run against it. Full originals are retained privately. The retirement gate test reads the original report wrapper's `report` field and calls the unchanged release checker with its recorded revision, legacy dataset, protocol-fixture environment, output budget 16 and minima 1 for each language.

Windows Python 3.14.8: **35 tests / 0.917 seconds / zero skips**. [Provenance](../evidence/failed-rehearsal-audits-2026-12-16.json) records source/input digests, all six local replay outcomes and 145 preserved prior artifacts. [Previous complete CI aggregate](../evidence/sampler-evidence-ci-49733447440.json) retains that source's failed conclusion. Current source/merge, new CI steps and conclusions are in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). No unchanged failed run was retried; the new workflow changes evidence collection.

This is synthetic CI evidence, not private staging or model acceptance. No new local load, model quality, GPU-memory, cost or real recovery measurements were made. Protected inputs, historical failures and the unsafe Arabic abstention remain unchanged. Independent review is pending at 0/30; final held-out inference and GPU startup remain paused. [Staging and enterprise dependencies](ACCEPTANCE-HANDOFF.md) remain open. Existing services, private settings, credentials, original database and shared state were untouched; nothing was deployed or merged.


[Retained switchback failure and pre-cleanup diagnostics](SWITCHBACK-FAILURE-CAPTURE.md) preserve the 17 December English ConnectTimeout as a blocking offline replay. Only failed/blocked owned CPU stages add filtered snapshots and fixed held-stream markers; original results and thresholds remain. No network-cause fix, model acceptance or live staging is claimed.
