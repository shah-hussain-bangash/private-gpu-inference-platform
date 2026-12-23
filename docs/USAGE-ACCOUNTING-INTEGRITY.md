# Usage accounting integrity

On 15 December 2026, six new synthetic regressions failed against parent source `c49b28b86ef691798e6dd0a7cebe19d55e1c8f66` (Windows Python 3.14.8, 0.266 s). A backend reporting zero prompt/completion/total usage after preflight counted ten prompt tokens could refund a fourteen-token reservation. Both memory and SQLite paths returned **200, 200**, allowing another request through a fourteen-token daily budget. Negative totals and reservations were also accepted.

The candidate validates usage at the gateway before successful completion: exact nonnegative integer counts within signed BIGINT range, all three required counters, a consistent sum, and prompt usage equal to the preflight count when one was obtained. The adapter's own validation remains in place. This gateway check also covers custom backends. Missing usage remains allowed and preserves the full reservation; no count is invented.

Malformed or contradictory usage produces a buffered 502. Streamed responses may already contain partial text and HTTP 200 headers; they end with `backend_failure`, without a successful completion or `[DONE]`. Failed observations have no usage. Both accounting implementations reject invalid reservations before admission. Invalid completion totals release request capacity while retaining the reservation; SQLite commits the lease expiry before raising. A database failure can still prevent lease release, leaving the existing expiry fallback in force.

The same six regressions pass after the fix (0.303 s). The expanded **10-test suite passes in 0.573 s, no skips**. It checks both accounting paths, valid reconciliation (two reservations of fourteen become twenty-four actual units), missing usage (200 then 429, fourteen retained), strict types/range/sums, and three sequential streamed failures in each supported downstream protocol without a capacity leak. One intermediate test incorrectly used a nonexistent `/generate` route and failed with 404; it was corrected to test the two protocols on the existing endpoint.

Related gateway/adapter/evidence verification passed **58 tests in 10.872 s**, with one skip because the optional OpenAI SDK was unavailable in Windows Python. Required CI installs the SDK.

These are CPU/ASGI fixtures with synthetic accounting units, not model quality, GPU load, performance, independent billing verification, or full service recovery. A backend can lie consistently about tokenization; completion tokens are not independently tokenized here. Output-cap enforcement by the real runtime and adapter compatibility still require acceptance. Native PostgreSQL is exercised by the existing CI rehearsal, but this milestone's new direct invalid-counter cases use memory and disposable SQLite only.

## Reproduce

From the repository root with its dependencies installed:

```powershell
python -m unittest discover -s tests -p test_usage_integrity.py -v
$env:PYTHONPATH='tests'
python -m unittest test_usage_integrity test_inference_capabilities test_vllm_stream_contract test_release_evidence
```

The [source and preservation ledger](../evidence/usage-accounting-provenance-2026-12-15.json) records the tested parent, candidate file hashes, local checks, and unchanged prior artifacts. GitHub checks and exact tested revisions are tracked in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Local lint/type tools were unavailable; those required checks run in CI. Ubuntu remained stopped, with no GPU startup or service changes.

Frozen English/Arabic quality criteria, prompts, datasets and actual label-review status remain unchanged. The held-out final run is pending owner review (0/30 pairs approved). Historical real-model quality, load and restart measurements retain their original revision; no fresh quality or recovery result is claimed. Private staging, live identity/IAM and enterprise acceptance remain open in the [acceptance handoff](ACCEPTANCE-HANDOFF.md).
