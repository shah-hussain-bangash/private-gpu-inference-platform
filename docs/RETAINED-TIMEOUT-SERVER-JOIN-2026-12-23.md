# Bounded server join for the retained timeout

The [follow-up offline audit](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51264095553) searched validated, filtered promotion-correlation traces in the original archive for failed probe `035cb5575c59435d9f025d6967250c3c`. It found **zero matching server records**, while all **351 successful caller IDs** had at least one retained event in each server component. This is bounded absence, not proof of server non-receipt or a network cause.

## Observed capture inventory

| Observation | Result |
| --- | ---: |
| Filtered trace files scanned | 4 |
| Retained rows revalidated/scanned | 11,907 |
| Gateway rows | 2,835 |
| Gateway HTTPX rows | 6,804 |
| Upstream rows | 2,268 |
| Distinct caller probe IDs | 352 |
| Successful caller IDs with any server record | 351 |
| Failed probe's matching server rows | 0 |
| Reported rejected/overflow rows | 0 |

All 351 successful IDs appear in gateway, upstream and gateway_httpx events individually. This counts IDs with retained events, not complete per-request lifecycles or one receipt per ID. No caller rows are counted as server evidence. Per-file byte digests and row counts are in the [permanent sanitized record](../evidence/retained-timeout-server-join-50982445492.json); Pod filenames, raw logs and marker contents are omitted.

No capture-error/pending marker or trace-limit row was reported. Nevertheless, the original [collector](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/ed0ad088cb7b88286423ed3b793f05bef8b12ea0/rehearsal/collect_correlation_body.sh) reads at most 20,000 log lines and 8,388,608 log bytes per container. Tail/byte omission can occur without a reported rejected row or marker. The audit does not independently validate full window coverage or compare clocks across processes.

## What this adds to the caller finding

The earlier [saved caller observation](RETAINED-TIMEOUT-OBSERVATION-2026-12-23.md) remains unchanged: English holdout-source-01-en, worker 1, caller-side connection.connect_tcp.failed / ConnectTimeout around 1,001 ms during baseline; the pair ended before or at promotion_requested. The server join now confirms that the failed ID is unmatched in the inspected filtered capture, with positive controls for all other caller IDs.

It does not identify packet fate, server non-receipt, a network-policy/routing/resource cause or a repair. Original run 50982445492 still fails the all-requests-complete gate. These probes repeat one exposed synthetic case per language; they are not a fresh bilingual model-quality result.

## Provenance and verification boundary

- Original archive: 842,031 bytes / 156 members; pinned SHA-256 and all member CRCs passed again. Selected caller/checkpoint byte digests are unchanged.
- Audit source `5c5739838e9a010374894c6ef940fca0a637115e`; tested merge `616b19538ee4395b811a9cbb3b24da044e36644d`. Original gate replay remains pinned to `ed0ad088cb7b88286423ed3b793f05bef8b12ea0` and requires block/exit 1.
- [Source and reproduction contract](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/5c5739838e9a010374894c6ef940fca0a637115e/docs/RETAINED-TIMEOUT-AUDIT.md). Seven added join methods supplement the unchanged nine archive methods; complete CI results are recorded on [PR #32](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/32).
- [Sanitized audit artifact](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51264095553/artifacts/17634315022) expires 23 March 2027. The sanitized record in Git is retained independently of that expiry; original ZIP bytes/raw logs were not republished.
- This inspection reuses saved files and does not retry the failed serving workload. Ordinary PR checks separately exercise disposable fixtures. No local/GPU, real-model, private-staging or full-service recovery acceptance follows.

This documentation/evidence-only update uses [skip ci], preserves earlier records and makes no new runtime CI claim. No prompt, dataset, threshold, serving timeout, credential or existing service change; no deployment or merge. Independent review remains 0/30 and final held-out inference stays paused.

## Follow-up CI is blocked by a separate Kubernetes failure

Source `5c5739838e9a010374894c6ef940fca0a637115e`, tested merge `616b19538ee4395b811a9cbb3b24da044e36644d`: original-archive audit, engineering and PostgreSQL passed. All three unit suites ran 141 methods; engineering/PostgreSQL/CPU skipped 1/0/3 respectively, and all 16 audit methods passed in each environment.

[CPU run 51264095554](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51264095554) then failed step 16, Verify Kubernetes admission, network policy and release rollback, with exit 1. The exact internal assertion is not exposed in its retained log. This is a new failure on a different source/run; no equivalence to the original timeout, common cause or causal repair is established. PR #32 remains draft/blocked. No unchanged retry or assertion/timeout adjustment was made.

Its [43-file artifact](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51264095554/artifacts/17632823681) is 26,105 bytes, GitHub-reported SHA-256 `cf27ed922f0a4f38fa9e88e1c659be9ee3607331535536b3da8ef77d636fdf4b`, expiring 30 December 2026 at 06:19:44 UTC. Metadata is retained; this new ZIP was not independently hashed/CRC-checked or inspected this turn. See the [source-bound CI/failure manifest](../evidence/retained-timeout-server-join-ci-51264095553.json).

The successful offline inspection of the original archive remains valid within its stated limits; it does not override the new failed workflow. Final rollout/recovery aggregate measurements were not reached/reported in that run. Historical measurements are not reassigned to this source.


## New regression failure now localized from saved gates

A separate offline inspection has localized run 51264095554 to stream-switchback: EN 11/12 and AR 12/12 complete/correct; holdout-number-02-en records generic client_timeout. All ten saved gates replay exactly and the two expected bad-candidate controls remain blocked. This clarifies the earlier unknown internal assertion without erasing that historical limitation. See the [saved switchback finding, original allow assertion and remaining limits](SAVED-SWITCHBACK-FAILURE-2026-12-23.md) and [sanitized replay record](../evidence/saved-switchback-failure-51264095554.json). The failed workload was not rerun; PR #32 remains draft/blocked.
