# Saved switchback gate failure — 23 December 2026

The failure in CPU run [51264095554](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51264095554) is now localized to the fresh-request gate during **stream-switchback**. This is separate from the earlier baseline TCP timeout in run 50982445492. Neither cause nor repair is established.

## Saved gate and original-source replay

| Stage/result | English | Arabic | Decision |
| --- | --- | --- | --- |
| promotion-preflight | 12/12 complete/correct | 12/12 complete/correct | allow |
| promotion-live | 12/12 complete/correct | 12/12 complete/correct | allow |
| promotion-restored | 12/12 complete/correct | 12/12 complete/correct | allow |
| stream-promotion | 12/12 complete/correct | 12/12 complete/correct | allow |
| **stream-switchback** | **11/12 complete/correct** | **12/12 complete/correct** | **block** |

The incomplete case is **holdout-number-02-en**, category extraction, outcome **client_timeout**. All 23 completed answers in this gate matched; one English request did not complete. This artifact does not record its duration, transport exception subtype or whether partial output preceded the timeout. Do not relabel it as ConnectTimeout using another incident's trace.

All ten saved release observations reproduced under the exact original gate code. Stable/rollback/isolated-stable and the five stages above were evaluated, while candidate and isolated-candidate blocks remain expected negative controls. The sole unexpected gate block is stream-switchback. These stages repeat exposed synthetic fixtures, not independent held-out model-quality evidence.

## Failing assertion and control-flow boundary

The immutable [source assertion](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/5c5739838e9a010374894c6ef940fca0a637115e/rehearsal/kind_network.sh#L654) requires allow after observe_release stream-$stage. The [switchback call](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/5c5739838e9a010374894c6ef940fca0a637115e/rehearsal/kind_network.sh#L673) executes it with stage switchback. The saved/replayed block therefore violates that allow assertion.

The function's stream resume and wait occur after this assertion. Successful held-stream completion, retirement and later pod-loss recovery are not demonstrated by this run. Cleanup route restoration is not proof of serving recovery.

## Archive, replay and test provenance

- Original source: 5c5739838e9a010374894c6ef940fca0a637115e; tested failed merge: 616b19538ee4395b811a9cbb3b24da044e36644d.
- Original archive **26,105 bytes / 43 members**: SHA-256 cf27ed922f0a4f38fa9e88e1c659be9ee3607331535536b3da8ef77d636fdf4b matched, and every member passed CRC verification.
- [Offline inspection run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51266148577): source bd79efd08c6cb471e92c7524bdcc294333a0b0b7, tested merge aebd6eb386b75a2b089e083d36d3f78d6969fe41. **23 focused tests / 0.016 seconds / no skips**, including seven new methods and sixteen prior audit controls.
- [Permanent sanitized replay and derivation](../evidence/saved-switchback-failure-51264095554.json). Original wrapper-byte digests and derived report-byte digests are recorded. The original CLI's gate object must equal the saved gate exactly; its separate input-report digest binds the derived bytes.
- [Inspector source/commands](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/bd79efd08c6cb471e92c7524bdcc294333a0b0b7/docs/SAVED-STAGE-FAILURE-INSPECTION.md) and [sanitized artifact](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51266148577/artifacts/17634611454). The artifact expires 23 March 2027; this sanitized Git record is retained independently.

Verification-only PR #33 targets the draft audit branch, so ordinary main-targeted workflows were not triggered. Only the focused offline test/replay job ran. No cluster, new serving request, GPU/model process or private staging was started, and the failed workload was not retried.

PR #32 remains draft/blocked. This evidence-only update uses [skip ci] and is not a new runtime CI pass. No timeout, assertion, quality threshold, prompt, dataset or credential change; no deployment or merge. Independent bilingual review remains 0/30, final held-out inference paused, and GPU/private-staging/full-service recovery acceptance remains pending.
