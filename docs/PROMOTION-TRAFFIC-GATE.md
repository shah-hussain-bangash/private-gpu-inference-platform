# Strict observed promotion traffic gate

The previous continuity summary required correct samples in each stable window, but allowed individual request failures. Against retained source `90325c288e2b0e369f9321d99846b109d02ced87`, its original summary code replays with exit **0** for **333/334 completed requests**, **166/167 correct pairs** and one English `ConnectTimeout`. This was a weak continuity criterion, not a corrupted counter or passing production SLO.

The new separate policy, `synthetic-promotion-traffic-v1`, requires every observed promotion-probe request to complete and match its expected synthetic output. The same retained inputs now return **exit 1 / block**, with only `all_requests_complete` failing. The timeout is retained; no timeout, retry, model prompt, dataset or frozen quality threshold is relaxed to make it pass. This is a stricter synthetic traffic gate, not a repair of the network failure.

## Policy and evidence checks

The gate consumes the promotion caller report and its bounded request checkpoint. It requires the existing two caller loops, fixed one-second request timeout, 0.1-second pause, known exposed two-case workload/dataset digest, ordered phase markers and nonempty baseline/promoted/restored windows. Both caller observations must reach the finish marker.

It independently recomputes per-language/request/pair totals and compares the reported summary. Probe IDs must be unique, diagnostic drops and checkpoint-write errors must be zero, and checkpoint start/request/finish records, metadata, phases and final summary must match the caller inventory. Strict JSON decoding, finite/type-correct timings, bounded inventories and allowlisted outcome labels prevent ambiguous input or arbitrary exception text from becoming a passing report or exported error. Reads are bounded to eight MiB per input and 1,000 pairs.

Exit **0** means this bounded observed synthetic traffic passed. Exit **1** means valid observations failed one or more policy checks. Exit **2** means invalid or unavailable evidence; it emits a sanitized blocking result. There is no pass-by-missing-data path. A well-formed, consistently fabricated bundle is outside these consistency checks: this does not authenticate its writer, attest a loaded model or establish independent acceptance.

The CPU CI job runs this gate after the existing Kubernetes/correlation/replacement checks and retains `promotion-traffic-gate.json` in the existing artifact upload, including on failure. Its inputs cover the promotion sampler's baseline/switch/switchback window. Deliberate pod-loss exercises have separate reports and are not included in this gate. Existing route/identity/rollback checks remain in force. If execution stops earlier, this gate remains not reached rather than being assumed passed.

No latency SLO, sustained-capacity target, ingress failover, database restoration or full-service recovery acceptance follows from passing one short caller trace. This gate does not replace the frozen English/Arabic challenge/held-out quality gates or grant release eligibility by itself.

## Retained failure — 16 December 2026

Original [CPU run 49722895743](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/49722895743), job `153170443638`, tested merge `8f0b07b49884a1d147ebd62b7515736221678ce3`, concluded success under its original controls. English completed 166/167 requests; Arabic 167/167; no completed answer was wrong. The English request timed out after **1.0018 s**, in baseline before promotion was requested. Its caller trace records `connection.connect_tcp.failed` / `ConnectTimeout`, no response headers and no matching server trace. Missing receipt does not prove nonreceipt or identify a failing network component. Root cause and any relationship to earlier timeouts remain unresolved.

The retained capture has 334 unique probe IDs, matching checkpoint/final records, 11,319 server trace rows and no reported drops/rejections. All 333 completed requests join one gateway receipt, one upstream receipt and matching response ID/outcome. These joins were observed in the private original artifact; the new gate itself assesses caller/checkpoint consistency, not those server joins.

[Selected two-input archive](../evidence/promotion-continuity-49722895743.zip) preserves original caller/checkpoint bytes, containing synthetic IDs, metadata and allowlisted events only. Network inventory, addresses, payloads, raw logs and credentials are excluded. The full GitHub ZIP stays private; its published digest differs from the selected ZIP digest, and both are retained in the [provenance ledger](../evidence/promotion-traffic-provenance-2026-12-16.json).

[Legacy summary replay](../evidence/promotion-traffic-legacy-49722895743.json) · [new strict blocking report](../evidence/promotion-traffic-block-49722895743.json) · [original 90325c2 publication CI](../evidence/local-smoke-ci-49722895671.json). Neither the legacy report nor its original CI conclusion is rewritten as if the new gate existed then.

## Verification and reproduction

The final local selection passed **43 tests / 0.855 s / no skips**, Windows Python 3.14.8. Ten new gate tests cover a clean 16-request synthetic trace, one timeout despite correct window samples, wrong completed output, forged totals, missing checkpoint data, changed timeout, early stopping, duplicate IDs, dropped diagnostics, ambiguous/nonfinite/missing input, invalid types/timing/private outcome labels and the retained real-CI synthetic failure.

```powershell
python -m unittest discover -s tests -p test_promotion_traffic_gate.py -v
$env:PYTHONPATH='tests'
python -m unittest test_promotion_traffic_gate test_promotion_diagnostics test_rehearsal_correlation test_rollout_probe test_correlation_audit test_replacement_audit
```

Extract the fixed selected ZIP into a new empty private directory and run:

```powershell
python -m rehearsal.promotion_traffic_gate <selected-directory>
# Expected exit 1 / block: 333 completed requests out of 334.
```

The old replay executes only the repository-owned Python summary snippet against retained JSON in a private directory; it starts no cluster and retries no request. All local tests are fixtures/offline replay. Current publication source/merge, CI results, skips and traffic-gate decision are tracked in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Lint/type checks run in CI; those tools are unavailable locally.

Frozen criteria, actual pending label review (0/30) and final held-out pause remain unchanged. No GPU/WSL startup, existing-service/credential/database change, shared migration, paid provisioning, external deployment or merge occurred. Historical quality failures, model feasibility and [private-staging/enterprise acceptance](ACCEPTANCE-HANDOFF.md) remain open.
