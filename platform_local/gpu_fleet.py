"""Read GPU inventory from a configured Prometheus service."""

import asyncio
from math import isfinite
import os
from time import time

import httpx

from platform_local.vllm_backend import validated_origin


LABELS = "UUID, Hostname, modelName, gpu"
JOB = '{job="private-inference-dcgm"}'
UTIL = f"DCGM_FI_DEV_GPU_UTIL_RATIO{JOB}"
LEGACY_UTIL = f"DCGM_FI_DEV_GPU_UTIL{JOB}"
QUERIES = {
    "util_percent": f"({UTIL} * 100) or {LEGACY_UTIL}",
    "used_mib": f"(DCGM_FI_DEV_FB_USED_BYTES{JOB} / 1048576) or DCGM_FI_DEV_FB_USED{JOB}",
    "free_mib": f"(DCGM_FI_DEV_FB_FREE_BYTES{JOB} / 1048576) or DCGM_FI_DEV_FB_FREE{JOB}",
    "sampled_at": f"timestamp({UTIL}) or timestamp({LEGACY_UTIL})",
}


class GpuFleet:
    def __init__(self, origin, token, *, transport=None):
        self.origin = validated_origin(origin)
        if not self.origin.startswith("https://") or not token or not token.isascii() or any(c.isspace() for c in token):
            raise ValueError("Configure the GPU fleet with a trusted HTTPS origin and a dedicated bearer token.")
        self.token = token
        self.transport = transport

    @classmethod
    def from_env(cls):
        origin = os.environ.get("PLATFORM_GPU_PROMETHEUS_ORIGIN")
        token = os.environ.get("PLATFORM_GPU_PROMETHEUS_TOKEN")
        return cls(origin or "", token or "") if origin or token else None

    @staticmethod
    async def query(client, name, expression):
        response = await client.get("/api/v1/query", params={"query": f"max by ({LABELS}) ({expression})", "limit": 257})
        payload = response.raise_for_status().json()
        data = payload["data"]
        if payload["status"] != "success" or data["resultType"] != "vector":
            raise ValueError("Prometheus did not return an instant vector.")
        rows = data["result"]
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get("metric"), dict)
                                             for row in rows[:257]):
            raise ValueError("Prometheus returned a malformed GPU vector.")
        return name, rows

    async def read(self):
        try:
            async with asyncio.timeout(6), httpx.AsyncClient(
                base_url=self.origin, headers={"Authorization": "Bearer " + self.token},
                transport=self.transport, timeout=5, trust_env=False, follow_redirects=False,
            ) as client:
                result = await asyncio.gather(*(self.query(client, name, query) for name, query in QUERIES.items()),
                                              return_exceptions=True)
            if any(isinstance(item, BaseException) for item in result):
                return {"state": "unavailable", "devices": []}
            return self.inventory(dict(result))
        except TimeoutError:
            return {"state": "unavailable", "devices": []}

    @staticmethod
    def inventory(series):
        devices = {}
        now = time()
        for name, rows in series.items():
            for row in rows[:257]:
                labels = row.get("metric", {})
                uuid = labels.get("UUID", "")
                if not isinstance(uuid, str) or not uuid or len(uuid) > 100:
                    continue
                try:
                    value = float(row["value"][1])
                except (KeyError, IndexError, TypeError, ValueError):
                    continue
                if not isfinite(value) or value < 0 or (name == "util_percent" and value > 100):
                    continue
                device = devices.setdefault(uuid, {"id": uuid, "node": str(labels.get("Hostname", ""))[:120],
                                                  "model": str(labels.get("modelName", ""))[:120],
                                                  "device": str(labels.get("gpu", ""))[:16]})
                device[name] = max(value, device.get(name, value))
        rows = sorted(devices.values(), key=lambda row: (row["node"], row["id"]))[:256]
        for row in rows:
            timestamp = row.get("sampled_at")
            age = max(0, round(now - timestamp)) if timestamp and timestamp <= now + 15 else None
            row["sample_age_seconds"] = age
            row["current"] = age is not None and age <= 120
        state = "empty" if not rows else "live" if any(row["current"] for row in rows) else "stale"
        return {"state": state, "devices": rows, "truncated": len(devices) > len(rows)}
