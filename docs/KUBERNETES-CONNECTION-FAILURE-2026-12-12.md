# Retained Kubernetes connection failure — 12 December 2026

A subsequent [read-only counter diagnostic](NETWORK-COUNTER-DIAGNOSTICS.md) collects evidence in future disposable rehearsals. No counters were retained for this original incident, so the new checks do not establish its cause or change its failed result.

The documentation-only case-study publication failed the unchanged CPU Kubernetes continuity check. This is a disposable protocol-fixture observation, separate from real-model GPU quality, private staging and full-service recovery. The failure remains valid; no timeout, retry, gate or serving code was changed and no unchanged-code rerun was requested to obtain a pass.

## Observed result

[Run 48955351280](https://github.com/shah-hussain-bangash/private-gpu-inference-platform/actions/runs/48955351280), job `150571939014`, tested source `511cc5de1a86f81fc926668b55102ed34d35de90` at merge checkout `fa64bb06293bb27885cc8af6d21f00417289465d`. Its 462 unit tests passed with four dependency skips before the Kubernetes step. The cluster was deleted by the owned cleanup trap after the failure.

| Observation | Retained result |
| --- | --- |
| Isolated stable caller | 85/86 completed requests; 42/43 correct bilingual pairs |
| Failure | One Arabic `ConnectTimeout`, approximately 1.002 seconds under the existing one-second caller setting |
| Completed wrong answers | Zero |
| Failed probe events | TCP connection started, TCP connection failed, caller failure; no response headers or gateway request ID |
| Later pairs | 40 correct pairs after the incomplete pair |
| Stable route | Service UID, selector, deployment revision and ready Pod UID equal before/during/after isolation |
| Caller checkpoint | Start, all 86 request records and finished summary match the final caller report; zero write errors |
| Isolated exported traces | 2,793 rows; zero rejected/overflow rows; 85 joined gateway request IDs/outcomes |
| Completed-request latency | Nearest-rank p50 22.3 ms, p95 58.7 ms, maximum 90.3 ms; excludes the timeout |

The timed-out probe has no matching receipt in the retained gateway/upstream traces, including the final cleanup snapshot. Missing trace records do not establish that the request was never received. The evidence locates the caller-observed failure at TCP connection establishment; it does not distinguish packet loss, connection handling, node/runner scheduling or other network causes. No packet capture, socket queue counters or synchronized network diagnosis was retained. Shared single-runner timing and instrumentation limit attribution; there is no proven language-specific cause.

The assertion at `rehearsal/kind_network.sh:423` requires every sampled pair to be correct. It correctly rejected this run. Earlier fixed replacement checks recorded stable allow, deliberately faulty candidate block and rollback allow. Candidate isolation probes also passed. The script stopped at isolated continuity; later healthy promotion, held-stream, retirement and Pod-loss stages were **not reached**. Those stages cannot be claimed as passing for this run.

## Retained inputs and replay

The [exact artifact ZIP](../evidence/kubernetes-correlation-48955351280.zip) is retained beyond the Actions artifact's seven-day lifetime. SHA-256 is `68187a3691b7a53cca50c602d29f90eea801d384f4e102fa01de59e168a6746d`, matching the uploader digest. Contents are existing synthetic fixture reports and allowlisted traces, not private model/application data. The [audit](../evidence/kubernetes-correlation-48955351280.audit.json) and [provenance](../evidence/kubernetes-correlation-48955351280.provenance.json) bind the source and replay inputs.

From the repository root, use a new temporary destination and extract only these audit inputs from the fixed repository archive:

```python
import tempfile
import zipfile
from pathlib import Path
from rehearsal.correlation_audit import main

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    with zipfile.ZipFile("evidence/kubernetes-correlation-48955351280.zip") as archive:
        for name in archive.namelist():
            if name == "isolated-stable-observations.json" or (
                name.startswith("isolated-correlation/")
                and name.endswith((".json", ".jsonl"))
            ):
                target = root / name
                if not target.resolve().is_relative_to(root.resolve()):
                    raise ValueError("Unsafe archive member")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))
    assert main([str(root)]) == 1  # Expected failed continuity audit.
```

The existing CLI returns **1**, with `passed: false`. Reported totals, unique probe IDs, checkpoint consistency and untruncated exports pass; five completeness/response/receipt checks fail. A new archived regression test checks this exact distinction, including the TCP event sequence and absent response ID. Passing that test means failure accounting works; it does not repair the timeout.

```powershell
python -m unittest discover -s tests -p test_correlation_audit.py -v
```

## Operational decision

Retain the failure alongside earlier English and Arabic timeout observations in the [correlation runbook](KUBERNETES-CORRELATION.md). A later diagnostic rehearsal should declare its hypothesis and retain caller/node connection evidence before cleanup; additional tracing can affect timing. Preserve the original timeout, single attempt and all-pairs-correct assertion. A later green run cannot erase this failure or prove its cause fixed.

No new model, GPU load, recovery, cost or final held-out experiment was run. Independent labels/final inference remain pending at the owner's request. Reliable GPU startup/host budget and supervision, private staging and enterprise acceptance remain open. The platform is not production-accepted.
