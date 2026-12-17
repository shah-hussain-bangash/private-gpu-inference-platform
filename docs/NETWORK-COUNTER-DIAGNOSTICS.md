# Network counter diagnostics

The [retained Kubernetes ConnectTimeout](KUBERNETES-CONNECTION-FAILURE-2026-12-12.md) has caller TCP-stage traces but no kernel socket counters. The new collector adds bounded, read-only evidence for future disposable CPU admission rehearsals. It does not repair or identify the cause of that historical failure; the original 85/86-request failure and unchanged continuity gate remain valid.

## What is collected

The parser exports ten allowlisted TcpExt counters: ListenOverflows, ListenDrops, TCPTimeouts, TCPSynRetrans, TCPReqQFullDoCookies, TCPReqQFullDrop, SyncookiesSent, SyncookiesRecv, SyncookiesFailed and TCPBacklogDrop. It records an approximate UTC collection time and a SHA-256 fingerprint of boot ID plus network-namespace identity. Raw boot IDs/netns numbers, other proc fields, addresses, socket endpoints, payloads, environment, credentials and process IDs are not exported. Unknown metrics are discarded; missing metrics remain explicit.

Snapshots are taken in the allowed caller Pod, up to 16 gateway Pod network namespaces and the owned Kind control-plane container. The shell requires the exact `kind-inference-cpu-admission` context and loopback API endpoint. Node reads require its existing Kind cluster label. Each remote command uses a five-second owned-client bound and only fixed proc/readlink commands. No listener, policy, namespace, controller, host setting or credential is changed by the collector. Wrong context/endpoint refuses before remote execution; inventory/read/cap gaps produce unavailable records.

The existing disposable script captures before the isolated stable sampler and after it stops, prints/preserves comparison JSON, and retains final counters alongside filtered traces before owned-cluster cleanup. The sampler's one-second request timeout, retries, workload, success criteria and release thresholds remain unchanged. Counter collection is diagnostic only; its errors do not convert a failing existing gate into a pass. A failure before the after-snapshot can leave only a baseline/final snapshot and must be reviewed as incomplete evidence.

## Interpretation and limits

Deltas require the same logical source, boot/network-namespace fingerprint and non-reversed UTC ordering. Source absence, unavailable capture, namespace replacement, counter decrease and missing metrics are explicit statuses; none becomes an assumed zero. Duplicate JSON/protocol/metric/source keys, nonfinite/noninteger/negative/overflow values and oversized inputs are refused. A counter decrease makes that source noncomparable rather than assuming a wrap/reset. The CLI exits 2 for malformed/unavailable input; successful comparison can still contain diagnostic gaps and never expresses release acceptance.

These are **network-namespace aggregate counters**, not per-request events. The rehearsal window includes intentionally denied policy probes, other connections and shared kernel/node traffic. Even a positive ListenDrops/TCPTimeouts delta does not identify which request or workload caused it. A zero delta cannot establish absence of packet loss or kernel/network trouble. Snapshots are sequential and approximate, with collection/scheduling overhead; no packet capture, synchronized causal diagnosis or measured zero-overhead claim follows. Compare with caller transport stages, filtered gateway/upstream receipts, route/Pod identities and exact phase boundaries. Missing receipts remain weaker than proof of nonreceipt.

## Local evidence — 14 December 2026

[Sanitized native sample](../evidence/network-counter-local-2026-12-14.json): one retained owned loopback TCP connection completed under WSL, all ten counters were comparable, and none of those aggregate counters increased in that short interval. Private snapshots stay outside Git; their hashes are retained. This is a diagnostic smoke check, not a serving-load, latency percentile, throughput, GPU-memory, recovery or real-model measurement. Repeated native unit checks are not pooled as independent performance samples.

[Source/test/preservation ledger](../evidence/network-counter-provenance-2026-12-14.json): final **48 tests / 5.310 s / no skips**, required lint/type checks passed. The selection includes 12 parser/native tests, five collector tests using owned executable stubs, eight correlation audits, four rollout-probe checks, seven replacement audits, ten trace tests and two replacement captures. POSIX/namespace/native checks ran locally; no live local Kubernetes cluster was contacted. Shell syntax is checked for the collector, correlation capture and Kind script.

The initial 28-case development run failed with three failures and two errors in 0.527 s because the test executable's newline literal was wrongly escaped. A raw-string fixture fixed that error; no production timeout/gate changed. Its empty trace-test filename pattern was corrected in later selections to include the actual trace/capture modules. Subsequent 35-case and 12-case checks passed before the final 48-case selection. A final shell-only tee publishes the already-sanitized comparison to CI logs; CI exercises that actual integration.

All **100 prior evidence artifacts** and seven protected inputs match parent bytes. The [previous offline-manifest CI summary](../evidence/offline-worker-manifest-ci-49276232967.json) retains original source 0883783, merge 5a9edf2 and runs; this is retention, not a new execution. Current remote checks, diagnostic outputs and exact source/merge revisions are recorded in [draft PR #19](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/pull/19). Actions snapshots follow the existing seven-day artifact retention; save permitted evidence before expiry if further investigation needs those raw sanitized snapshots.

## Reproduce

From the repository root in the existing locked application environment:

```bash
python -m unittest discover -s tests -p test_network_counters.py -v
python -m unittest discover -s tests -p test_network_counter_collector.py -v
python -m unittest discover -s tests -p test_correlation_audit.py -v
python -m unittest discover -s tests -p test_rehearsal_correlation.py -v
bash -n rehearsal/collect_network_counters.sh rehearsal/collect_correlation.sh rehearsal/kind_network.sh
python -m rehearsal.network_counters local
python -m rehearsal.network_counters compare /private/network-counters-before.jsonl /private/network-counters-after.jsonl
```

The local command only reads fixed proc metadata; keep actual shared-workstation counter snapshots private. Cluster capture is only for an explicitly owned disposable admission rehearsal: `bash rehearsal/collect_network_counters.sh`. Do not point it at other projects or a live deployment. No local cluster/model was created here. Existing services, private configuration and credentials are preserved. Overall release remains blocked pending independent review and authorized final inference, feasible contained startup, verified live worker identity/profile, actual model/application quality and layered recovery/private staging acceptance.
