# Retained CPU switchback failure — 21 December 2026

Implementation source: `5fec9401c68d7f4efc857cc8fefa41e716e39772`. Tested merge: `d8db4415c8e0e7e9cf186926abd39054b7e1a6a5`. [CPU run 50807079501](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50807079501) failed; overall release remains **blocked**.

## Verified results and failed gate

| Scope | Result |
| --- | --- |
| Native Windows related tests | 100 / 24.305 s / zero failures/errors / two capability skips |
| Engineering quality | 1,165 / 82.792 s / four skips; passed, 80% coverage, browser/lint/configured types/image security passed |
| PostgreSQL rehearsal | 1,165 / 81.331 s / four skips; passed, including dedicated database, restore and crash fixtures |
| CPU unit selection | 1,165 / 71.568 s / seven skips; passed, including all eight new staging-intake methods |
| Kubernetes switchback | **Failed**: promotion-restored serving gate blocked |
| Isolated caller / replacement audits | Passed within their separate synthetic scopes |
| Later promotion-traffic gate | **Blocked**, exit 2: `invalid_or_unavailable_promotion_input` |

[Source-bound CI aggregate](../evidence/staging-intake-ci-50807079803.json). Passing units and earlier audits do not override the failed serving gate.

## Exact failure and correction of the log-label interpretation

The logged `promotion-regular-client-before-gate unreachable` is an **expected negative network control**, not the failure. The [workflow script](../rehearsal/kind_network.sh) subsequently captures preflight, live-route and restored-route evaluations.

| Repeated 24-case CPU fixture stage | English completed/matched | Arabic completed/matched | Decision |
| --- | --- | --- | --- |
| promotion-preflight | 12/12 | 12/12 | allow |
| promotion-live | 12/12 | 12/12 | allow |
| promotion-restored | **11/12** | 12/12 | **block** |

The failed case is `holdout-uncertainty-03-en`, category abstention, probe `c31c86a5203e4cadbbf13110bb5d14a1`. Its caller diagnostic records TCP connect starting and then failing with **ConnectTimeout at 5,003.9651 ms**, before a response/header observation. It is a transport failure with no completed answer, not evidence of a new linguistic abstention error.

Service UID, selector, deployment revision and ready Pod UID in the restored-route snapshot match the origin. This verifies route **metadata** restoration, while the failed serving probe prevents full correctness/recovery acceptance. Missing exported server receipt does not establish non-receipt or explain the network cause.

The script stops at its restored-stage allow assertion. The later continuous promotion sampler is not reached, so its traffic gate correctly refuses missing/unavailable input. This is distinct from the completed earlier route snapshots. No timeout, quality threshold or missing result was changed to make the run pass.

All cases here reuse exposed **CPU protocol-fixture** data (fixture dataset SHA-256 `91ccb2c5546fccb41292e9f80354177ac5251fe102a7981ef074e905a2c6ebd4`). They are not the frozen fresh held-out set, real-model results or independent samples pooled across stages.

## What passed separately

The isolated caller audit retains **92/92 completed/correct requests across 46 pairs**; nearest-rank completion latency p50/p95/max is **24.2/75.5/93.4 ms**. This is a short synthetic CPU observation, not sustained GPU capacity, throughput, cost or RTO evidence.

Replacement fixtures retain 24 completed/joined requests per stable/candidate/rollback stage. Stable and rollback pass 12/12 in each language; the deliberately faulty CPU candidate passes EN 12/12 but AR 11/12 and is blocked. These intended fixture controls do not diagnose or erase the later switchback timeout.

The network cause remains **not established**. Aggregate network counters cannot be attributed to this request; earlier historical TCP failures remain separate incidents. The CI cluster was deleted during cleanup, so missing live node/Pod state cannot be reconstructed. Further investigation needs a separately bounded disposable experiment with request-correlated, pre-cleanup network/endpoint evidence; it was not started here.

## Immutable retention and offline replay

[Original CI ZIP](../evidence/kubernetes-admission-failure-50807079501.zip): **316,346 bytes**, **92 entries**, **3,759,040 uncompressed bytes**. SHA-256:

`64ec2c3c56670a23739e492d2d95a1db1172c54dabff4fd99a702e4dee485509`

[Archive audit](../evidence/kubernetes-admission-failure-50807079501.audit.json) validates paths, duplicate names, symlink/encryption refusal, bounded sizes, CRC reads and per-entry hashes. Selected credential-pattern checks found no signals; this is a reviewed CI synthetic bundle, not an independent privacy or authenticity certification. [Provenance, original diagnostics and preserved inputs](../evidence/kubernetes-admission-failure-50807079501.provenance.json).

Local offline replay returned **0** for isolated correlation, **0** for replacement, and **2/block** for promotion traffic. The three serving gates also recompute exactly as **allow/allow/block** from the original exposed CPU-fixture reports and unchanged criteria; no requests are rerun. No cluster or model starts:

```powershell
if ((Get-FileHash -Algorithm SHA256 -LiteralPath '.\evidence\kubernetes-admission-failure-50807079501.zip').Hash.ToLower() -ne '64ec2c3c56670a23739e492d2d95a1db1172c54dabff4fd99a702e4dee485509') { throw 'Archive digest mismatch' }
$replay = Join-Path ([IO.Path]::GetTempPath()) ('gpu-replay-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path "$replay" -ErrorAction Stop | Out-Null
python -m zipfile -e .\evidence\kubernetes-admission-failure-50807079501.zip "$replay"
python -m rehearsal.correlation_audit "$replay"       # observed exit 0
python -m rehearsal.replacement_audit "$replay"       # observed exit 0
python -m rehearsal.promotion_traffic_gate "$replay"  # observed exit 2 / block
```

The follow-up commit contains only documentation/archive evidence and uses `[skip ci]` to avoid rerunning unchanged runtime code. [GitHub documents this mechanism and pending required checks](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs). The failed implementation run remains authoritative; skipped/new-head checks do not become passing acceptance. Runtime, workflow and test trees are verified unchanged. No causal network repair is claimed.

[Advisory intake implementation](STAGING-EVIDENCE-INTAKE.md) remains software-verified. Independent review stays 0/30; final inference paused; GPU supervision, intended private staging, representative/off-host/full-service recovery and enterprise acceptance remain open. No paid resources, existing services/settings/credentials/shared-state change, model/GPU/WSL startup, external deployment or merge.
