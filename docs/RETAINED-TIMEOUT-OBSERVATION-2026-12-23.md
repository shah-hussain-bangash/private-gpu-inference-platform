# Original timeout observed from the retained archive

On 23 December 2026, the [offline audit](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51261947778) inspected the original artifact from failed CPU run 50982445492 and replayed its saved gate inputs against original source `ed0ad088cb7b88286423ed3b793f05bef8b12ea0`. The original serving workload was not rerun.

## Confirmed caller observation

| Field | Observed value |
| --- | --- |
| Failed case/language | holdout-source-01-en / English |
| Caller worker | 1 |
| Probe ID | 035cb5575c59435d9f025d6967250c3c |
| Caller outcome | client_timeout |
| Transport event / exception | connection.connect_tcp.failed / ConnectTimeout |
| Caller trace elapsed at connection failure | 1,001.2115 ms |
| Request start/end from sampler origin | 4.5432 / 5.5447 seconds |
| Duration from those rounded timestamps | 1,001.5 ms |
| Phase | Baseline; pair ended at or before promotion_requested |
| Dropped caller diagnostic events | 0 |

The trace records connection.connect_tcp.started at 0.5769 ms, connection.connect_tcp.failed at 1,001.2115 ms and caller.failure at 1,001.4666 ms. It does not record a successful TCP connection or response headers. These are caller observations, not proof about server receipt or packet fate.

English completed/matched 175/176 requests; Arabic 176/176. These repeatedly probe one already-exposed synthetic source case in each language, not 176 independent quality examples. Completed outputs were correct; the English incomplete request still blocks the unchanged all-requests-complete requirement.

This directly observed caller record confirms the earlier [aggregate-derived baseline bound](PROMOTION-BASELINE-LOCALIZATION-2026-12-22.md). Other retained ConnectTimeout incidents remain separate.

## Provenance and original blocking decision

- Original ZIP: **842,031 bytes**, **156 members**. The complete archive SHA-256 matched `e6524371e93442a7de0cf5c4a6844d7861ef11001868c1e1eeed2fbb1df1c363`, and every member passed CRC checking.
- Original caller/checkpoint byte digests matched the original gate's replay output. Its observed exit was **1**, decision **block**, with **all_requests_complete** the only false gate check. A successful audit is not a passing original serving gate.
- Audit implementation `16e741d47e1e9dc0bee5ad49c681addf40119295`; tested PR merge `c88d48d32c188e62599684c0fdff749985b494cf`. [Auditor contract and commands](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/16e741d47e1e9dc0bee5ad49c681addf40119295/docs/RETAINED-TIMEOUT-AUDIT.md).
- [Permanent sanitized observation](../evidence/retained-timeout-observation-50982445492.json). The new [sanitized Actions artifact](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/51261947778/artifacts/17633251354) contains summary and aggregate gate JSON only and expires 23 March 2027. The original ZIP still expires 29 December 2026; its raw bytes/logs were not republished.
- The original-source replay read saved files only. It did not start inference or a cluster. Normal PR #32 checks separately test the new tool and unchanged disposable fixtures; their results are recorded on that PR.

## Unresolved cause and acceptance

No server-log join or packet inspection was performed. The archive may contain bounded server correlation records, but they were not scanned by this focused audit. A caller-side connect timeout does not establish a network-policy, routing, packet-loss or resource-contention cause. Missing records in a bounded capture would not establish such a cause either.

This resolves the prior inability to inspect the saved caller record during workstation unavailability. It does not repair the timeout, accept zero-loss serving, or satisfy model/GPU, authorized NAWA, private-staging or full-service recovery milestones. Independent review remains 0/30 and final held-out inference stays paused.

This documentation/evidence update preserves the original failed gate. No original-workload retry, new model/GPU measurement, prompt/dataset/threshold change, deployment or merge occurred. The evidence-only commit uses [skip ci]; it is not a new runtime CI pass.


## Bounded filtered-server join — 23 December 2026

A follow-up offline audit scanned four filtered promotion trace files / 11,907 retained rows. The failed probe has no matching server record; all 351 successful caller IDs appear in each server component. No capture warning was reported, but original tail/byte bounds can omit records without warnings. This is bounded absence, not proof of non-receipt, packet loss or a cause. See the [server-join observation and limits](RETAINED-TIMEOUT-SERVER-JOIN-2026-12-23.md) and [permanent sanitized record](../evidence/retained-timeout-server-join-50982445492.json). The original blocking decision and caller observation are preserved.
