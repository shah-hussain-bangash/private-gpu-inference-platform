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

## Offline incident evidence path

A separate [retained timeout audit](RETAINED-TIMEOUT-AUDIT.md) verifies one archived fixture, selects two saved inputs and replays the original source gate. Its expected blocking exit is separate from successful inspection. The serving path, release policy and existing workflows remain unchanged.

The retained audit now joins the failed caller ID to filtered promotion server traces. Caller events do not count as server receipt, and elapsed times from different processes are not globally ordered. Missing files, capture warnings and bounded no-match results remain explicit; see [correlation limits](RETAINED-TIMEOUT-AUDIT.md).
