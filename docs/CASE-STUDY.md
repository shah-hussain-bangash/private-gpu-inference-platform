# Private inference platform · Architecture case study

## The decision

A team serving Arabic and English workloads needs to decide when to operate a private model and when to use a managed endpoint. This project stages the private option behind a gateway and defines the evidence needed to make the hosting decision. The first test workload uses synthetic inputs. The decision remains open until the team measures real model quality, latency, capacity and cost under comparable conditions.

## Architecture and trade-offs

| Decision | Why it was made | What to review before production |
| --- | --- | --- |
| Keep the serving process on pod-local loopback | The gateway is the exposed application boundary. It authenticates callers and limits concurrent work before forwarding a request. | Verify organization identity, trusted ingress, network policy and credential rotation in the target environment. |
| Start with one GPU slot and a Recreate deployment | The design can be rehearsed with one allocated GPU and avoids reserving capacity for two simultaneous revisions. | A replacement may interrupt service. Measure restart time and decide whether the availability objective justifies standby capacity. |
| Gate release confidence on synthetic output as well as readiness | A running endpoint can return an incorrect result. The release rehearsal checks both Arabic and English after a change. | Use a representative frozen evaluation and thresholds agreed with the application owner before promoting a real model. |
| Keep benchmark and incident evidence separate from payloads | The benchmark records outcomes and timings. The health watcher and journal store transitions and a local acknowledgement. | Establish operational retention, alert delivery and organization-authenticated acknowledgements. |

## Verified results

The [hosted CI run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46917399142) tested commit [`3b026bb`](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/commit/3b026bb076b1e1e24914213666aa7add6a7328a7). The [permanent evidence summary](../evidence/cpu-rehearsal-46917399142.json) was derived from three workflow artifacts after checking their ZIP digests against GitHub's artifact metadata.

| Check | Observed result |
| --- | --- |
| Automated tests | **32 passed**. |
| Loopback benchmark | **16 of 16** measured requests completed and matched the fixture responses, eight per language across the two load profiles. |
| Container benchmark | **16 of 16** measured requests completed and matched their expected responses. The gateway ran as UID **10001**, with the fixture reachable over shared loopback. |
| Kubernetes admission and network | Server dry runs passed on Kubernetes **v1.37.0**. Applied policy allowed the approved client, blocked the wrong label and namespace, and blocked direct sidecar access and the tested outbound path. |
| Controlled serving restart | In the **CPU loopback fixture**, 0.5523 seconds elapsed from first observed unready to first successful inference. The gateway stayed live. The outage and acknowledgement persisted in the local journal. |

### The release that readiness alone would have accepted

| Kubernetes fixture stage | English exact response | Arabic exact response | Unauthenticated request |
| --- | --- | --- | --- |
| Stable | Pass | Pass | HTTP 401 |
| Candidate after rollout | Pass | **Fail** | HTTP 401 |
| Previous version after rollback | Pass | Pass | HTTP 401 |

The deliberately regressed candidate reached Kubernetes readiness. The separate application check caught the Arabic failure. Kubernetes then restored the prior release and the same caller verified both languages again. This demonstrates the quality check and rollback procedure in a CPU fixture environment. The [full bilingual rollout](KUBERNETES-REHEARSAL.md#verified-bilingual-rollout) later ran 24 cases at each stage. The ready candidate missed one Arabic citation and the gate triggered rollback. All 24 matched after restoring the known-good revision. In a later [caller measurement](KUBERNETES-REHEARSAL.md#caller-disruption-measurement), 56 of 82 probe requests failed to complete across the rollout and rollback. The first correct bilingual pair after the rollback marker took 7.48 seconds on the disposable CPU cluster. In the [isolated candidate rehearsal](KUBERNETES-REHEARSAL.md#isolated-candidate-gate), a separate evaluator rejected the same quality fault while the stable Service returned 94/94 exact probe responses and kept its original pod and route.

## Real-model CPU baseline

A separate [CPU evaluation](BILINGUAL-EVALUATION.md#real-model-cpu-baseline) served a real 0.5B Qwen model through the gateway. All 18 requests completed, with exact matches of 4/9 in English and 0/9 in Arabic. This gives a baseline for the small model under test and shows why HTTP success and bilingual quality are recorded separately. A [pinned diagnostic rerun](BILINGUAL-EVALUATION.md#why-the-cpu-model-missed-the-arabic-cases) reproduced the result and found extra prose, unsupported details and incomplete values. The [constrained decoding experiment](BILINGUAL-EVALUATION.md#constrained-decoding-at-64-output-tokens) produced valid answer formats in all 18 cases and increased exact matches from 4 to 6. Twelve answers were still incorrect, so format compliance cannot serve as a release quality gate. A [24-case held-out run](BILINGUAL-EVALUATION.md#replication-on-24-held-out-cases) reached 24/24 valid formats and 7/24 exact answers under the same constraint. Arabic extraction and citation each scored 0/4. A [larger-model comparison](BILINGUAL-EVALUATION.md#comparing-05b-and-15b-models-on-cpu) raised constrained exact matches from 7/24 to 15/24, including improvements in Arabic extraction and citation. Nine answers still failed strict scoring. The [release decision replay](BILINGUAL-EVALUATION.md#release-decision-from-recorded-evidence) blocks that candidate at an illustrative 60% minimum per language. English passes at 8/12 while Arabic falls short at 7/12.

## Next boundary to verify

For an approved GPU session, pin model, container and driver versions and follow the [hardware rehearsal](GPU-REHEARSAL.md). Record a successful real inference, assess the frozen bilingual dataset, measure throughput and tail latency under the same workload, capture GPU telemetry and run a timed restart. Record the actual attributable cost and use the [hosting decision review](HOSTING-COMPARISON.md) to compare with an approved managed endpoint. Production acceptance also requires an agreed availability objective, a named operator and an approved data boundary.

The [passing-candidate rehearsal](KUBERNETES-REHEARSAL.md#promote-and-restore-an-approved-candidate) verified the complementary path. The same Service sent all 24 verification requests to the promoted pod, then sent all 24 to the original pod after restoration. EndpointSlice identities and per-pod completion counters independently confirmed the route change. A [continuous caller rehearsal](KUBERNETES-REHEARSAL.md#caller-continuity-across-promotion-and-switchback) then recorded 84/84 exact requests across promotion and switchback at low load. With [two concurrent caller loops](KUBERNETES-REHEARSAL.md#two-concurrent-callers-across-cutover), 406/406 requests completed with exact answers, and the two gateway counters reconciled with the caller trace. A [held-stream rehearsal](KUBERNETES-REHEARSAL.md#in-flight-streams-during-route-changes) then verified that open streams finished on their original pods while the new route passed 24/24 bilingual checks in both directions. The [retirement rehearsal](KUBERNETES-REHEARSAL.md#retire-a-pod-after-its-stream-drains) then verified zero active requests before removing the candidate pod and confirmed 24/24 exact answers after removal. The [pod-loss rehearsal](KUBERNETES-REHEARSAL.md#interrupt-a-stream-by-removing-its-pod) deliberately removed a retired pod with one active stream, recorded a transport interruption without a completion event, and verified 24/24 fresh answers on the surviving route. The [active-pod-loss rehearsal](KUBERNETES-REHEARSAL.md#recover-after-loss-of-the-active-pod) measured single-replica recovery through the same Service. It recorded 15 incomplete requests, a correct bilingual pair after 6.71 seconds, and a full gate pass after 10.01 seconds. In the later [replica comparison](KUBERNETES-REHEARSAL.md#compare-pod-loss-with-one-and-two-replicas), one replica left 17/40 probes incomplete. Two replicas returned 60/60 exact answers, including 29 while only the survivor was ready. The later [worker-loss rehearsal](KUBERNETES-REHEARSAL.md#stop-and-recover-a-serving-worker) exposed a detection window with 41 incomplete probes out of 88. After the failed worker's endpoint was withdrawn, all 14 survivor-window probes and the 24-case gate passed. In a [bounded-retry rehearsal](KUBERNETES-REHEARSAL.md#measure-one-bounded-retry-during-worker-loss), 21/50 detection-window probes were exact on their first attempt and 41/50 were exact after retries. The policy recovered 20 answers with 29 extra attempts.
