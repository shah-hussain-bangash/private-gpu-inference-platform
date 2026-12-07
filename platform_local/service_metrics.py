"""Bounded cumulative counters and histograms, without request payloads."""

import json
from collections import Counter


BOUNDS = (10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 30000, 120000)


def increments(outcome, duration_ms, first_delta_ms, usage):
    values = {('gpuops_requests_total', outcome): 1}
    for name, value in (("duration", duration_ms), ("first_delta", first_delta_ms)):
        if value is None:
            continue
        metric = f"gpuops_{name}_milliseconds"
        values[(metric + "_count", "")] = 1
        values[(metric + "_sum", "")] = value
        for bound in (*BOUNDS, "+Inf"):
            if bound == "+Inf" or value <= bound:
                values[(metric + "_bucket", str(bound))] = 1
                break
    if usage:
        for kind in ("prompt", "completion"):
            values[("gpuops_tokens_total", kind)] = usage[kind + "_tokens"]
    else:
        values[("gpuops_usage_unavailable_total", "")] = 1
    return values


def encode(values):
    lines = []
    for name in ("gpuops_requests_total", "gpuops_tokens_total", "gpuops_usage_unavailable_total"):
        lines.append(f"# TYPE {name} counter")
        for (metric, label), value in sorted(values.items()):
            if metric == name:
                key = "outcome" if name == "gpuops_requests_total" else "kind"
                suffix = "{" + key + "=" + json.dumps(label) + "}" if label else ""
                lines.append(f"{name}{suffix} {value}")
    for kind in ("duration", "first_delta"):
        metric = f"gpuops_{kind}_milliseconds"
        lines.append(f"# TYPE {metric} histogram")
        cumulative = 0
        for bound in (*BOUNDS, "+Inf"):
            cumulative += values.get((metric + "_bucket", str(bound)), 0)
            lines.append(f'{metric}_bucket{{le="{bound}"}} {cumulative}')
        for suffix in ("_sum", "_count"):
            lines.append(f"{metric}{suffix} {values.get((metric + suffix, ''), 0)}")
    return "\n".join(lines) + "\n"


class ServiceMetrics:
    """Process-local view for standalone gateways; managed gateways persist atomically."""
    def __init__(self):
        self.values = Counter()

    def observe(self, outcome, duration_ms, first_delta_ms, usage):
        self.values.update(increments(outcome, duration_ms, first_delta_ms, usage))

    def render(self):
        return encode(self.values)
