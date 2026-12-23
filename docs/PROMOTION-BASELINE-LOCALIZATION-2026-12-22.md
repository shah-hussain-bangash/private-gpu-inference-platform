# Derived baseline localization of the 22 December timeout

The retained aggregate for [CPU run 50982445492](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/50982445492) places its sole incomplete pair **at or before the promotion-request marker**. This is a derived phase bound from reported aggregates and the exact interval implementation, not a raw-trace replay, packet diagnosis or repair. The original promotion-traffic gate remains **block**.

## Inputs and consistency checks

Implementation `ed0ad088cb7b88286423ed3b793f05bef8b12ea0`; tested PR merge `8c9ec8101755f8ab78d005d7f5dce4f0fb1914ba`.

- [Retained aggregate](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/1777c664f6f3a793294f0334b1aef238f66d8d84/evidence/promotion-route-capture-ci-50982445465.json#L546), blob `e1f54389a3f9def81cbbe1bc73e216b4e15d13cd`: 352 requests, 351 completed, one client_timeout, zero completed wrong answers; 176 pairs, 175 correct.
- [Source interval rule](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/ed0ad088cb7b88286423ed3b793f05bef8b12ea0/rehearsal/kind_network.sh#L1048), blob `b02b437e99ce39521ab1beb04c4d48c4c5f16fae`: overlap requires pair start < window end and pair end > window start. The source blob was reread at both implementation and aggregate revisions and matches.
- [Machine-readable derivation](../evidence/promotion-baseline-localization-50982445492.json). Seven arithmetic/source-rule consistency checks passed through the available JavaScript tool. No unit suite, original-revision CLI or CI workflow was executed for this documentation-only analysis.

| Reported window | Overlapping pairs | Correct overlapping pairs | Noncorrect |
| --- | ---: | ---: | ---: |
| Baseline | 52 | 51 | 1 |
| Promotion | 6 | 6 | 0 |
| Promoted | 58 | 58 | 0 |
| Switchback | 5 | 5 | 0 |
| Restored | 60 | 60 | 0 |

Window counts overlap and must not be added as independent samples. Their difference identifies which windows overlap the sole noncorrect pair.

## Derivation

Let the pair start/end be s/e, the promotion-request marker be a, and promotion-converged be b. Baseline overlap implies s < a. The promotion window is positive (0.4601 seconds), so s < a < b.

The same pair does not overlap the promotion window: every overlapping pair there is correct and there is only one noncorrect pair overall. Under the source rule, not(s < b and e > a) must hold. Since s < b, e <= a follows.

Thus, conditional on the retained aggregate being accurate, the sole incomplete pair finished no later than the promotion-request marker. Its client timeout belongs to that pair. Calling this a promotion-traffic gate failure describes the checking workflow; it does not establish that a selector switch caused the timeout.

The result does not identify the failed language, probe ID, exact request duration or exception subtype. In particular, this analysis does not relabel the generic client_timeout as ConnectTimeout. Other retained incidents with known ConnectTimeout traces remain separate.

## Archive and next diagnostic boundary

GitHub metadata was rechecked: artifact `17514344315` is available, 842,031 bytes, expiring **29 December 2026 at 05:42:16 UTC**. GitHub reports SHA-256 `e6524371e93442a7de0cf5c4a6844d7861ef11001868c1e1eeed2fbb1df1c363`. This turn did not independently hash/CRC-check, extract or replay those ZIP bytes.

The next diagnostic step remains inspection of the original caller observations, strict gate/checkpoint inputs and matching bounded correlation records. Confirm the failed request identity/language/timestamps and where its transport stopped. Absence from a bounded server log alone cannot establish where a request was lost. The current GitHub metadata/text read tools have not supplied that archive-content inspection, and workstation execution remains unavailable.

No code, timeout, retry, assertion, threshold, prompt, model or dataset changed. This evidence-only commit uses [skip ci]; it is not a new CI pass or an unchanged retry of the failed run. No real-model, GPU, latency, throughput, full-service recovery or cost measurement was made. Independent review remains 0/30, final held-out inference stays paused, private staging remains pending, and no merge/deployment occurred.


## Saved caller inspected offline — 23 December 2026

The pinned archive has now passed digest/CRC verification in a separate offline CI audit. The saved failed probe is English holdout-source-01-en, with a caller-side TCP ConnectTimeout before promotion was requested. Replaying the original gate still returns block/exit 1, with only all_requests_complete false. This observation supersedes the earlier archive-inspection limitation without rewriting that historical record. See the [actual caller finding, source/run bindings and remaining limits](RETAINED-TIMEOUT-OBSERVATION-2026-12-23.md) and [sanitized observation](../evidence/retained-timeout-observation-50982445492.json). No server/packet cause or repair is established.
