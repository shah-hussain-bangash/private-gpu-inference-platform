# System and data architecture

## Logical architecture

```mermaid
flowchart LR
  App["Approved application"] --> G["Private gateway"]
  G --> S["Versioned vLLM service"]
  S --> GPU["Kubernetes GPU node"]
  G --> T["Metrics and audit"]
  S --> T
```

The gateway validates workload identity and policy, bounds request size and generation, then forwards to the active revision. vLLM streams results back through the gateway. The serving endpoint is reachable from the approved gateway and health path within the serving environment. The external comparison endpoint is reachable only from an isolated benchmark runner and receives synthetic fixtures only. It is not a fallback for production requests.

### Request contract

One chat-generation route accepts a model alias, bounded messages and bounded generation parameters. Workload identity comes from a verified token. The gateway assigns an opaque correlation ID and returns structured error categories with that ID. Streaming clients receive a documented terminal outcome. Unauthorized requests fail before routing, quota or saturation errors provide a bounded retry signal, and work stops when timeouts or cancellation allow safe termination. The client never automatically retries a partially streamed response. Readiness is distinct from process liveness and requires the intended model to be ready to serve.

### Release and comparison paths

An approved build records the model weight digest, tokenizer revision, image digest, runtime and driver compatibility, and artifact origin. A release operator starts a candidate revision and routes only the selected validation traffic to it. Rejected candidates route back to the last accepted revision. A simultaneous live canary requires enough capacity for both revisions. A one-GPU sequential rehearsal measures rollback including model reload, without claiming continuous serving.

A frozen synthetic Arabic–English dataset, evaluation rules and load profile produce run manifests and measurements for private and managed test endpoints. The architecture decision compares configurations after quality and latency checks using the same workload and explicitly defined cost windows.

## Data inventory and lifecycle

| Data | Owner and handling |
| --- | --- |
| Prompt and generated response | Application owner. Transient processing in the serving environment, without payload logging or persistent cache in the baseline. Any retention needs a documented purpose and approval. |
| Identity and request metadata | Platform owner. Retain minimal identifiers, timestamps, status and revision for authorized troubleshooting. Restrict access and record approved retention before staging. |
| Model and release manifests | Release owner. Store signed or integrity-verified metadata and approved artifacts in a restricted registry. Preserve the last accepted revision for rollback. |
| Benchmark dataset and results | Evaluation owner. Synthetic or explicitly publishable inputs with version, language, expected result and provenance. Public evidence contains approved aggregates and reproducible configuration. |
| Metrics, audit and cost | Operations and budget owners. Separate aggregate metrics from access and release events. Use bounded metric dimensions, protected timestamps and approved retention. Publish only redacted summaries. |

## Architecture decisions to review

| Decision | Baseline choice and trade-off |
| --- | --- |
| Hosting | Compare private and approved managed hosting on the same synthetic workload. Private hosting offers deployment control and adds GPU operations and utilization risk. |
| Runtime and orchestration | Use vLLM on Kubernetes as the target where hardware supports it. Use a deterministic local backend first to exercise contracts. Select the actual GPU/model pair using memory and benchmark evidence. |
| Release capacity | Use sequential release rehearsal on one GPU. Require separately verified parallel capacity before enabling a live canary. |
| Network and data boundary | Private serving path with explicit inbound identity and controlled egress. No automatic export to the managed comparison service. |
| Availability | One GPU is the test scope. Production node-loss recovery needs a replacement-capacity plan or redundant capacity, with the chosen design justified against the required recovery objective. |

References · [vLLM serving](https://docs.vllm.ai/en/latest/serving/online_serving/) · [Kubernetes probe behavior](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

[Gateway configuration invariants](FINITE-GATEWAY-SETTINGS.md) require positive integer capacity and finite positive integer/float timeout seconds. Validation occurs at factory construction; existing admission, generation/delivery deadlines and cleanup retain their behavior for supported settings.

[Coalesced operations refreshes](RELEASE-REFRESH-COALESCING.md) use one shared promise and one pending flag, preserving requests made during an active snapshot batch. A follow-up snapshot lets release-action callers await updated display state. Network operations remain cooperative; release authority stays in the server.

[Readiness contract extraction](STRICT-READINESS-CONTRACT.md) requires boolean True at the basic route and a boolean result in the managed helper. Ordinary unexpected callback faults no longer terminate the canary guard; existing generation/policy stop transactions handle candidate_unready. Liveness, admission and model acceptance remain distinct.

[Uniform streaming delivery allowance](STREAM-DELIVERY-BOUND.md) covers ASGI headers/body sends and backend iteration for every workload mode. Generation completion and confirmed client delivery remain distinct. The extraction changes the delivery-timeout selection, retaining the existing release and accounting paths.

[Memory limiter ownership](MEMORY-REQUEST-OWNERSHIP.md) tracks only active IDs per workload and releases one admitted owner once. Duplicate active admission is rejected before another slot/arrival entry. Shared storage and policy limits remain unchanged; fresh IDs and paired limiter APIs are required.

[Shared exact quality comparison](EXACT-BILINGUAL-THRESHOLDS.md) places one private-context Decimal product helper in the evaluator for reuse by evaluator status and release_gate scoring. Case counting, schema and policy inputs remain unchanged; intended revision binding and approval persistence stay separate.

## Upstream finish-state boundary

A vLLM request supports one text choice, one supported finish signal and a required DONE marker. Frame validation precedes text exposure, and post-finish choices fail the request. This transport contract is separate from semantic answer quality and loaded-model identity; see [scope and compatibility](VLLM-FINISH-STATE.md).

## Recovery observer acceptance boundary

The single-English-fixture observer requires correct baseline and post-outage inference around observed upstream unready while gateway health is alive. Attempt/deadline records do not prove a model restart, gateway failover or database/full-service recovery. See [correct-answer recovery](CORRECT-ANSWER-RECOVERY.md).

## Release evidence representation

Release-report bytes pass through the strict JSON decoder before the existing case/summary and policy assessment. Duplicate decoded keys and non-finite values fail input validation; valid allow/block semantics and exact-byte input digests remain. See [contract and caller boundary](STRICT-RELEASE-JSON.md).
