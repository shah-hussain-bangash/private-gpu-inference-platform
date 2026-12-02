# Acceptance and benchmark protocol

Local evidence for A1–A3 is recorded in [local gateway verification](LOCAL-VERIFICATION.md). The local control path for A6 is recorded in [local model release](LOCAL-RELEASE.md). The [vLLM rehearsal guide](GPU-REHEARSAL.md) records HTTP integration evidence for A4–A5 tooling. The [recovery drill](RECOVERY-DRILL.md) records local HTTP evidence for the A7 observation path. [Health transition monitoring](HEALTH-MONITORING.md) records the local event generation, persistence and simulated acknowledgement path for A8. Production delivery and named operator acknowledgement remain pending. The [frozen bilingual evaluation](BILINGUAL-EVALUATION.md) records a versioned 18-case test and checks each language against an agreed threshold. Real model quality, GPU timings, costs and target-environment acceptance remain pending.

## Test matrix

| ID | Scenario | Evidence and pass condition |
| --- | --- | --- |
| A1 | Approved and unapproved callers | Approved requests complete. Invalid or expired identity receives a controlled rejection and causes zero upstream inference requests. |
| A2 | Saturation, timeout and cancellation | A burst beyond configured limits yields bounded queue size and explicit rejection. Cancellation and partial streams have a defined terminal outcome. |
| A3 | Data boundary | Synthetic marker never appears in restricted sinks or default logs. External benchmark destination accepts only the synthetic comparison workload. |
| A4 | Bilingual quality | Arabic and English cases have expected results and scoring rules. Each language meets thresholds agreed before the run. Report exclusions and evaluator method. |
| A5 | Capacity and cost | Each measured workload records latency, throughput, GPU utilization and cost. State the highest tested load that meets the agreed quality and latency requirements. |
| A6 | Candidate rejection and rollback | Candidate that misses acceptance criteria is rejected. Existing revision resumes serving and passes smoke checks. Record whether traffic paused and for how long. |
| A7 | Serving process failure | Terminate a serving process in the rehearsal environment. Verify readiness behavior and measure elapsed time to the first successful post-recovery sample. |
| A8 | Alerts and operational handover | A controlled failure produces an actionable alert. Named operator acknowledges it and follows the runbook. |
| A9 | Environment teardown | Record final compute state and identify retained resources, their cost owners and the spend evidence. |
| A10 | Production readiness | Verify identity, network and data boundaries in the target environment. Record capacity, restore and node-loss results against approved objectives. Obtain application, platform and operations acceptance before real traffic. |

## Benchmark method

Freeze a dataset revision and evaluator, including English and Arabic cohorts, expected outputs, input lengths and generation bounds. Include a range of short and long inputs. Use the same input set, load profiles and success rules across hosting options. Record any model, sampling, runtime or service differences. Run warm-up separately. Publish concurrency, request mix, sample size, run count, measurement window and observed variance. Include timeouts and errors rather than removing them from capacity analysis.

Capture p50 and p95 time to first token, p95 completion latency, successful requests per second, tokens per second, peak or distribution of GPU utilization and GPU memory, and failure counts by category. Report throughput and tail latency together. Capture client-observed metrics at a comparable network boundary, and clearly identify metrics a provider does not expose. Define steady-load and burst tests before execution. Freeze numeric release limits at the end of design review or initial calibration and before comparing variants.

Calculate cost per 1,000 successful requests as total run cost divided by successful requests, multiplied by 1,000. Show GPU and supporting resources, included time, and any estimated amounts. Use the same reporting assumptions and analyze idle capacity separately when projecting monthly cost. Publish quality and cost together so the cheapest configuration is evaluated only where it meets requirements.

## Evidence template

For every run capture UTC time, Git commit, environment, region where approved, GPU model and count, image digest, model revision, dataset digest, load profile, thresholds, observed results, pass/fail status, incident or release timeline, redacted receipt or cost basis, reviewer and evidence link. Use the categories planned, measured locally, GPU rehearsal, hosted staging and accepted production to describe maturity.

Reference · [vLLM serving benchmark CLI](https://docs.vllm.ai/en/stable/benchmarking/cli/)
