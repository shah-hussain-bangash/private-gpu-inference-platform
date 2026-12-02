# Kubernetes GPU rehearsal

## What is packaged

A single pod contains the gateway and one vLLM container with one NVIDIA GPU. The gateway exposes the internal ClusterIP service on port 8000. vLLM binds to pod-local loopback on port 8001. NetworkPolicy permits access to the gateway only from approved client-labelled pods in the named namespace and declares no pod egress. Kubernetes NetworkPolicy requires a compatible network plugin. Node traffic, policy exceptions and privileged access such as port-forwarding need separate cluster checks. This rehearsal uses synthetic inputs over the approved private path.

The model is staged on a read-only claim. The deployment uses two immutable image references and two existing Kubernetes Secret keys. It configures no model download, external provider fallback, public ingress or cloud provisioning. One pod and the Recreate strategy mean replacement can interrupt service. This deployment is intended for a bounded rehearsal.

## Before provisioning

- Obtain approval for a Kubernetes namespace, a client namespace, duration and spend. Confirm a schedulable `nvidia.com/gpu` device, compatible driver and container runtime, compatible network policy enforcement and sufficient CPU, RAM, GPU memory and storage. Resource and context limits in the template are starting values for a small model.
- Confirm the gateway base image and vLLM image digests and GPU architecture support. The vLLM container runs with UID 2000 and GID 0, following the compatible official CUDA image's non-root configuration. Verify that the chosen pinned image accepts the configured entrypoint, can write its runtime cache, and can read the model volume in the target cluster.
- Stage approved model and tokenizer files at the root of the existing persistent volume claim. Record their revisions, checksums and license. Preserve the previous approved model claim and manifest for rollback. The service does not pull weights at startup.
- Use the cluster's approved secret provisioning method to create keys `gateway-token` and `upstream-token`. Do not write values into the manifest or repository. Restrict who can label client pods, change NetworkPolicies and port-forward to the workload.
- Prepare one approved client pod labelled `private-inference-client=approved`. Use an independently managed test caller for denied-path checks.

## Build and review the deployment

Use approved image references and registry credentials in your deployment environment. Build the gateway, push to the approved registry, then resolve the resulting immutable digest. Verify both images and model artifacts before applying.

```bash
docker build --build-arg "PYTHON_BASE=$APPROVED_PYTHON_BASE" -t "$GATEWAY_BUILD_TAG" .
python3 -m deploy.render --namespace "$REHEARSAL_NAMESPACE" --client-namespace "$CLIENT_NAMESPACE" \
  --model-pvc "$MODEL_PVC" --secret "$INFERENCE_SECRET" \
  --gateway-image "$GATEWAY_IMAGE_DIGEST" --vllm-image "$VLLM_IMAGE_DIGEST" > rehearsal.json
kubectl apply --dry-run=server -f rehearsal.json
```

Verify the current cluster context, the rendered object names and the server dry-run before applying. Once approved, apply `rehearsal.json` and wait for the Deployment to become available. Check that model serving becomes ready, the approved client can generate with its application token, and an unapproved client cannot reach the service. From an authorized cluster test workload, also verify the raw serving port cannot be reached and disallowed outbound traffic is blocked.

## Benchmark, recover and clean up

Run the [benchmark](GPU-REHEARSAL.md) and [recovery observer](RECOVERY-DRILL.md) against the approved gateway. For the observer's upstream-only restart scenario, use an authorized pod-level port-forward on the gateway port. A normal Service can remove an unready pod from its endpoints, so observing through the Service can lose gateway liveness while the pod is still running. Use port-forward only for the operator drill and use separate client pods to verify NetworkPolicy.

Reapply the previous reviewed manifest to rehearse a version rollback and verify the restored model with synthetic inference. Record workload availability during the change and any failure to schedule replacement capacity. In the disposable environment, remove only the rehearsal objects after collecting the results and confirm termination of any rented GPU capacity through the provider. PVC, Secret and namespaces are externally managed prerequisites.

## CPU cluster release rehearsal

The hosted CPU workflow reuses the rendered gateway, Service and NetworkPolicy with a test sidecar. Before applying the policy, it confirms that all three test clients and the egress witness are reachable. After applying it, it checks the allowed client and the blocked label, namespace, egress, and serving-port paths. At each stage, the approved client runs all 24 held-out bilingual cases through the authenticated ClusterIP service and checks that a request without credentials returns HTTP 401. The release gate requires 12/12 exact matches in each language for this deterministic fixture. A candidate reaches Kubernetes readiness and returns the wrong Arabic citation in one case. Its gate decision triggers a rollback to the captured stable Deployment revision. The same client then repeats the full gate to verify recovery. Each stage's evaluation and decision are retained alongside the network checks. The fixture supplies deterministic outputs and does not establish real bilingual model quality or GPU rollout behavior.

## Evidence status

Twenty-one automated tests passed, including three deployment checks for immutable image references, selectors, the serving boundary and secret references. The render CLI produced a Deployment, Service and NetworkPolicy. The hosted CPU workflow has verified the container build, restricted Pod admission and live network enforcement in a disposable cluster. Real GPU scheduling, model readiness, benchmark and recovery measurements remain pending.

References · [Kubernetes GPU scheduling](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/) · [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) · [vLLM Docker deployment](https://docs.vllm.ai/en/latest/deployment/docker/)

## Verified bilingual rollout

The [hosted Kubernetes run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46931736593) verified the quality-driven rollback on Kubernetes v1.37.0. The [verified report](../evidence/kubernetes-bilingual-release-46931736593.json) retains all 72 case outcomes and the artifact checksum.

| Stage | English exact match | Arabic exact match | Gate |
| --- | ---: | ---: | --- |
| Stable | 12/12 | 12/12 | Allow |
| Ready candidate | 12/12 | 11/12 | Block |
| Restored stable | 12/12 | 12/12 | Allow |

All 24 requests completed at each stage. Unauthenticated requests returned HTTP 401 throughout. The single failed case was `holdout-source-01-ar`. The authorized client retained access while the tested cross-namespace, wrong-label, direct-serving, and outbound paths remained blocked under the applied policy.

## Caller disruption measurement

A sampler in the approved client pod starts with a successful bilingual pair, continues through the candidate rollout and rollback, and ends after the restored release passes the full gate. It sends the two citation requests from the held-out corpus sequentially. After each pair it pauses 250 ms, with a one-second network timeout per request. The sampler retains outcomes and exact-match flags.

The caller report separates incomplete requests from completed but incorrect bilingual pairs. The rollback timing starts at a monotonic marker recorded immediately before the rollback command and ends when a correct pair that started after the marker finishes. This measurement includes command dispatch, Kubernetes replacement and sampling delay. It is a measurement from the disposable CPU cluster and covers one bilingual pair at low load.

The [hosted caller measurement](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46932604503) recorded **41 probe pairs**. Seven returned two exact answers, six completed with an incorrect answer, and 28 had an incomplete request. Of 82 sampled requests, 56 failed to complete: 45 transport or protocol errors, nine client timeouts, and two backend failures. The first correct pair after the rollback marker completed in **7.48 seconds**. The full release gate also confirmed 24/24 exact matches after rollback. The [verified trace](../evidence/kubernetes-rollout-caller-46932604503.json) preserves the per-request outcomes and timing markers for this run.

## Isolated candidate gate

The CPU workflow evaluates a second Deployment through its own ClusterIP Service. Its NetworkPolicy allows the labelled evaluator and blocks the regular stable caller. The candidate must pass the full bilingual gate before any handoff to the stable Service. The exercise injects one Arabic citation error and removes the rejected workload. The stable Service selector, Deployment revision, and ready endpoint pod are checked before, during, and after the candidate test. A separate client continually samples the stable endpoint.

The fixture uses two CPU workloads with a shared test token and distinct routing and network permissions. A real parallel GPU rehearsal would need enough capacity to keep the stable and candidate models loaded at the same time, along with separately scoped credentials.

The [hosted run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46933051379) rejected the isolated candidate at 12/12 English and 11/12 Arabic. The evaluator reached the candidate, and the regular caller and wrong-namespace caller were blocked. The stable endpoint returned **94/94 exact probe responses** across 47 pairs, including 35 pairs while the candidate was being tested. The Service selector, Deployment revision and ready pod stayed the same across three snapshots. For comparison, the in-place replacement exercise earlier in the same run had 46 incomplete requests out of 78 probes. These are separate low-load samples within a single fixture run. The [verified evidence](../evidence/kubernetes-isolated-candidate-46933051379.json) covers the candidate rejection path.

## Promote and restore an approved candidate

The [hosted promotion rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46933986247) evaluated a healthy CPU fixture through the evaluator-only Service. After a 24/24 pass, the script withdrew the evaluation Service, admitted approved callers to the candidate pod, and changed the stable Service selector with a JSON Patch that checked its previous value. It kept the original Deployment running.

| Stage | Exact matches | Pod serving the requests |
| --- | ---: | --- |
| Candidate evaluation | 24/24 | Candidate |
| Stable Service after cutover | 24/24 | Candidate |
| Stable Service after restoration | 24/24 | Original |

The stable Service UID stayed the same. EndpointSlice pod identities and gateway completion counters agreed on the destination. The regular caller was blocked from the evaluation endpoint before the gate passed. Requests without credentials returned HTTP 401 in all three stages. The [verified promotion evidence](../evidence/kubernetes-service-promotion-46933986247.json) contains the route snapshots, per-language results, and per-pod counter deltas. This was a planned switch and switchback in a CPU fixture. It validates routing and quality at the checkpoints. The following rehearsal measured caller continuity during a repeat of that switch and switchback.

## Caller continuity across promotion and switchback

The [hosted continuity run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46934383140) kept both CPU fixture pods available and sent the two bilingual citation probes through the stable Service while its selector changed. The caller paused 100 ms after completing each sequential pair. All **84 requests completed with exact answers** across 42 pairs. Four pairs overlapped the promotion window and three overlapped switchback. The longest observed interval between completed correct pairs was **307.4 ms**. Endpoint snapshots verified the candidate and original pod after their respective switches.

The [verified trace](../evidence/kubernetes-cutover-continuity-46934383140.json) retains every request outcome and the transition markers. A pair can overlap two windows, so the window counts can sum to more than the number of distinct pairs. This was one low-load, single-client CPU run. The inter-pair interval includes the sampling cadence and request time. The next run exercised two concurrent callers. Long-running streams, GPU behavior, and a production availability objective require separate evidence.

## Two concurrent callers across cutover

The [hosted concurrent run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46934819093) used two caller loops in the approved client pod. Each loop sent the bilingual citation cases sequentially, then paused 100 ms between pairs. Each settled stage held for at least five seconds. The trace showed two requests in flight from the caller's perspective during both promotion and switchback.

| Measurement | Result |
| --- | ---: |
| Correct requests | 406/406 |
| HTTP 429, timeouts, and incomplete requests | 0 |
| Bilingual pairs overlapping promotion | 5 |
| Bilingual pairs overlapping switchback | 5 |
| Completed requests on original pod | 260 |
| Completed requests on candidate pod | 146 |

The per-pod completion counts summed to the caller count and confirmed both pods served requests. The longest observed interval between completed correct pairs was 214.8 ms, including sampling cadence and request time. The [verified trace](../evidence/kubernetes-concurrent-cutover-46934819093.json) preserves each request outcome and interval. These are short requests from one client pod in a single CPU fixture run. The next rehearsal checks an already-open stream during both route changes.

## In-flight streams during route changes

The [hosted streaming rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46935777711) started a synthetic server-sent event stream through the stable Service before each switch. The fixture emitted the serving pod's identity and kept the stream open. After Kubernetes selected the new pod and that pod passed the complete bilingual gate, the rehearsal released the older stream. It completed with the same pod identity and a terminal completion event.

| Route change | Pod that finished the open stream | New route exact answers | First fragment to completion |
| --- | --- | ---: | ---: |
| Promotion | Original | 24/24 | 4.501 s |
| Switchback | Candidate | 24/24 | 4.509 s |

The gateway counters recorded one completion on the old pod and 24 on the new pod in each direction. The [verified evidence](../evidence/kubernetes-in-flight-streams-46935777711.json) preserves event order, route snapshots, and gate outcomes. Both pods stayed running for the exercise. These are two bounded CPU fixture streams. The next rehearsal validates pod removal after the stream has drained.

## Retire a pod after its stream drains

The [hosted retirement rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46940106326) switched traffic back to the original pod while the candidate held an open stream. The candidate's authenticated metrics reported one active request after the original route passed its bilingual checks. The candidate completed that stream and then reported zero active requests. The script checked that the original pod was still selected before scaling the candidate Deployment from one replica to zero, with a replica-count precondition.

The candidate pod disappeared **1.46 seconds** after the scale marker. The original Service retained its original pod and passed **24/24 exact matches** after removal. The [verified evidence](../evidence/kubernetes-drained-retirement-46940106326.json) contains the active-request snapshots, stream events, route identity, and gate results. This was a planned retirement with a single held CPU fixture stream. The following rehearsal injects interruption after switching traffic away.

## Interrupt a stream by removing its pod

The [hosted pod-loss rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46942506651) started a synthetic stream on a fresh candidate pod and switched the Service back to the original pod. After the original route passed 24/24 bilingual checks, the retiring candidate still reported one active request. The script then deleted that specific pod with a one-second grace period. [Kubernetes delete reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_delete/).

The held stream ended with a transport interruption **2.13 seconds** after the deletion marker. The client saw the opening fragment and received no completion event. After the old pod disappeared, the original route retained the same Service and pod identities and returned **24/24 exact answers** again. The [verified evidence](../evidence/kubernetes-pod-loss-stream-46942506651.json) contains the stream observations, authenticated activity count, route snapshots, and three full gate results. This is one controlled CPU fixture interruption with a healthy destination already accepting traffic. The following rehearsal measures loss of the live serving pod.

## Recover after loss of the active pod

The [hosted active-pod-loss run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46945078086) deleted the only pod serving the stable endpoint after the spare Deployment had been removed. The normal Deployment reconciliation brought up a replacement pod. The Service UID and selector and the Deployment revision stayed the same. [Kubernetes ReplicaSet reference](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/).

| Measurement | Observed result |
| --- | ---: |
| Sampled requests completed | 25/40 |
| Incomplete requests | 15/40 |
| Completed responses with a wrong answer | 0 |
| First incomplete pair to first correct pair | 6.36 s |
| Deletion marker to first correct pair | 6.71 s |
| Deletion marker to full gate pass | 10.01 s |
| Exact answers in recovered full gate | 24/24 |

The incomplete requests included 11 transport or protocol errors and four client timeouts. The first attempt exposed an empty EndpointSlice shape that the observation script did not handle. The corrected poll treats both empty and null endpoint lists as having no ready pod. The [verified trace](../evidence/kubernetes-live-pod-recovery-46945078086.json) comes from the successful rerun. These are sample-based timings from a single-replica CPU fixture, with one caller and a 250 ms pause after each pair. Recovery under production load and GPU startup require separate measurements.

## Compare pod loss with one and two replicas

The [hosted comparison](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46949206346) deleted one live pod in each configuration. Both scenarios reused the same Service, 24-case bilingual release gate, and one caller sampling the same bilingual pair with a fresh connection per request. Gateway counters confirmed that both pods handled baseline probes before the two-replica failure. The EndpointSlices then showed one surviving pod and subsequently the survivor plus a new replacement. [Kubernetes EndpointSlice reference](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

| Measurement | One replica | Two replicas |
| --- | ---: | ---: |
| Sampled requests completed with exact answers | 23/40 | 60/60 |
| Incomplete sampled requests | 17 | 0 |
| Exact answers in the full gate after recovery | 24/24 | 24/24 |

With two replicas, **29/29** probes that started and finished in the observed single-ready-endpoint window were exact. Both ready endpoints were restored **6.69 seconds** after the deletion marker. These runs used a disposable, single-node CPU cluster. The observation windows and denominators reflect their respective recovery sequences. The experiment covers one pod loss and short synthetic requests. The [verified evidence](../evidence/kubernetes-replica-recovery-comparison-46949206346.json) contains both request traces and the endpoint snapshots.

## Stop and recover a serving worker

The [hosted worker-loss rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46952969026) used two CPU fixture replicas on separate kind workers and pinned the approved caller to the control-plane node. It stopped one worker container, waited for the Kubernetes Node and ready endpoints to reflect the loss, and tested the surviving route before restarting the worker. [Kubernetes node monitoring reference](https://kubernetes.io/docs/concepts/architecture/nodes/).

| Measurement | Observed result |
| --- | ---: |
| Stop marker to the worker's Ready status becoming Unknown | 50.23 s |
| Stop marker to observing only the surviving ready endpoint | 50.63 s |
| Incomplete probes during that detection window | 41/88 |
| Exact probes with only the survivor ready and the failed worker stopped | 14/14 |
| Full bilingual gate with the failed worker stopped | 24/24 |
| Restart marker to two ready endpoints | 10.04 s |
| Restart marker to exact passes on the recovered pod and stable Service | 18.97 s |

In the [initial run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46951865584), a request timed out after Kubernetes showed both endpoints ready. The updated rehearsal retains each gate attempt and requires a full pass directly on the restarted worker's pod and through the stable Service. Both checks passed on their first attempts in the rerun. The [verified evidence](../evidence/kubernetes-worker-loss-46952969026.json) preserves the endpoint snapshots, probe timings, and release-gate reports. This test used a single Docker host, one control plane, two virtual workers, and short CPU fixture traffic. It measures a stopped worker container with a manual restart.

## Measure one bounded retry during worker loss

The [hosted retry rehearsal](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46954772156) used a single caller loop with fresh connections. A synthetic probe can make one retry after a network error, a timeout, or an HTTP 502, 503, or 504 received before any stream fragment. The caller waits 100 ms before retrying and limits each attempt to one second. It never retries after observing a fragment.

| Detection-window result | Observed |
| --- | ---: |
| Exact on first attempt | 21/50 |
| Exact after the retry policy | 41/50 |
| Additional attempts | 29 |
| Exact answers recovered by retry | 20 |
| Still incomplete | 9/50 |
| Slowest logical request | 2.105 s |

These counts pair the first and final outcomes of the same 50 logical probes entirely within the 46.93-second detection window. The retry policy changes actual request pacing, so this is a within-run comparison of attempts. After only the surviving endpoint was ready, all 14 sampled probes and the full bilingual gate passed. The restarted pod required two full gate attempts. The Service passed its first full gate after restart. The [verified attempt-level evidence](../evidence/kubernetes-worker-loss-retries-46954772156.json) is scoped to short CPU fixture probes.

## Compare worker failure detection profiles

The [hosted matrix run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46956269313) exercised worker loss once per profile on separate kind clusters. Both jobs used the same Kubernetes version, controller image, gateway base digest, topology, bilingual dataset, and retry policy. The default job left node monitoring and HTTP/2 health checks at their built-in settings. The faster job set the controller monitor grace period to 30 seconds and the monitor period to two seconds. It set HTTP/2 idle and ping limits to 15 and five seconds respectively so their sum stayed below the grace period. The workflow checked the effective flags and environment in the running controller pod. [Kubernetes controller reference](https://kubernetes.io/docs/reference/command-line-tools-reference/kube-controller-manager/).

| Measurement | Defaults | Faster profile |
| --- | ---: | ---: |
| Stop marker to worker marked unready | 48.34 s | 27.97 s |
| Stop marker to only the survivor ready | 48.75 s | 28.40 s |
| Incomplete probes in the detection window | 16/58 | 7/35 |
| Full bilingual gate while the stopped worker was offline | 24/24 | 24/24 |
| Restart marker to both recovery gates passing | 20.31 s | 19.58 s |

The faster profile cut the observed routing detection window by **20.34 seconds (41.7%)**. Probe counts reflect the different window lengths and retry pacing. The [verified comparison](../evidence/kubernetes-node-detection-comparison-46956269313.json) records both traces and their controller settings. Each profile was measured once. The experiment did not evaluate false node-failure detection during delayed heartbeats or loaded GPU clusters.

## Compare delayed node heartbeats

In a separate `heartbeat-pause` exercise, each disposable kind CPU cluster paused only the kubelet process for 36 seconds on a worker serving one of two inference pods. The container runtime and both pods kept running. The exercise sampled the worker's Node Ready condition, ready Service endpoints, and Lease renewal. It then sent the same 24 authenticated English and Arabic checks directly to the affected pod before resuming kubelet. Use **Actions → Worker-loss CPU rehearsal → Run workflow**, then choose `heartbeat-pause` to reproduce both profiles.

| Controller profile | Node Ready during the direct check | First observed withdrawal from ready endpoints | Exact answers from the paused worker's pod | Exact answers through the Service after resume |
| --- | --- | --- | --- | --- |
| Kubernetes defaults | True | No withdrawal observed during the 36-second pause | 24/24 | 24/24 |
| Faster overrides | Unknown | 31 seconds into the pause | 24/24 | 24/24 |

The same pod endpoints returned in both runs. Together with the earlier worker-stop test, this shows the trade-off: the faster configuration shortened the observed worker-loss detection window from 48.75 to 28.40 seconds and also withdrew a serving pod during a brief loss of heartbeats. Each profile was exercised once with the deterministic CPU fixture. Timings are sampled observations for these clusters.

[GitHub Actions run](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/46971937906) · [Archived observations and gate results](../evidence/kubernetes-heartbeat-pause-46971937906.json) · [Kubernetes node heartbeats](https://kubernetes.io/docs/concepts/architecture/nodes/#heartbeats)
