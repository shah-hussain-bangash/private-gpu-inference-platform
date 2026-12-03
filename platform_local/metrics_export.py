"""Use bounded Prometheus text gauges for a rolling telemetry window."""

import json


def encode_overview(overview: dict, workloads: list[dict], alerts: dict) -> str:
    telemetry = overview["telemetry"]
    lines = []

    def gauge(key, help_text, values):
        values = [(labels, value) for labels, value in values if value is not None]
        if not values:
            return
        lines.extend((f"# HELP {key} {help_text}", f"# TYPE {key} gauge"))
        for labels, value in values:
            suffix = "{" + ",".join(f"{name}={json.dumps(label)}" for name, label in labels.items()) + "}" if labels else ""
            lines.append(f"{key}{suffix} {value}")

    gauge("gpuops_request_window_minutes", "Rolling observation window duration.", [({}, telemetry["window_minutes"])])
    gauge("gpuops_requests_in_window", "Observed requests by outcome within the window.", [
        ({"outcome": outcome}, count) for outcome, count in sorted(telemetry["by_outcome"].items())
    ])
    gauge("gpuops_success_percent_in_window", "Percent of observed requests completed.", [({}, telemetry["success_percent"])])
    for suffix in ("gateway_duration", "first_delta"):
        gauge(f"gpuops_{suffix}_p95_milliseconds", "Measured p95 latency for successful requests.",
              [({}, telemetry[f"p95_{suffix}_ms"])])
    gauge("gpuops_revision_ready", "Serving revision observed ready (1) or unavailable (0).", [
        ({"revision": row["revision"]}, int(row["ready"])) for row in overview["health"]
    ])
    gauge("gpuops_workload_inflight", "Current admissions by configured workload.", [
        ({"workload": row["name"]}, row["inflight"]) for row in workloads
    ])
    gauge("gpuops_alert_deliveries", "Retained alert events by delivery state.", [
        ({"state": state}, alerts.get(state, 0)) for state in ("pending", "delivered", "failed")
    ] if alerts.get("enabled") else [])
    split = overview.get("release", {}).get("canary")
    canary = overview.get("canary", {})
    gauge("gpuops_canary_traffic_percent", "Configured share of new requests sent to the candidate.",
          [({}, split["percent"] if split and not canary.get("expired") else 0)])
    if evidence := canary.get("evidence"):
        gauge("gpuops_canary_samples", "Candidate executions retained for this stage.", [({}, evidence["samples"])])
        gauge("gpuops_canary_success_percent", "Percent of candidate executions completed.",
              [({}, evidence["success_percent"])])
        gauge("gpuops_canary_p95_milliseconds", "Measured p95 for successful candidate executions.",
              [({}, evidence["p95_ms"])])
    return "\n".join(lines) + "\n"
