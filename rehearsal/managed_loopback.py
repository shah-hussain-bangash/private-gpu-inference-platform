"""Exercise durable releases over HTTP with isolated synthetic model fixtures."""

import asyncio
import json
import os
import secrets
import socket
import tempfile
from contextlib import AsyncExitStack
from pathlib import Path

import httpx

from platform_local.benchmark import FIXTURES, sample
from rehearsal.evaluate import DATASETS
from rehearsal.loopback import git_revision, start_server, stop_process


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


async def wait_ready(client, process):
    async with asyncio.timeout(10):
        while True:
            require(process.returncode is None, "Gateway exited while starting.")
            try:
                if (await client.get("/readyz")).status_code == 200:
                    return
            except httpx.TransportError:
                pass
            await asyncio.sleep(0.05)


async def inference(client, revision):
    response = await client.post("/v1/chat/completions", json={
        "model": "local-test", "messages": [{"role": "user", "content": FIXTURES[0][1]}],
    })
    require(response.is_success, f"Inference failed with HTTP {response.status_code}.")
    require(response.headers["x-model-revision"] == revision, "Unexpected routed revision.")
    require(response.json()["result"] == FIXTURES[0][2], "Unexpected inference result.")
    for fixture in FIXTURES:
        result = await sample(client, fixture)
        require(result[1] == "completed" and result[-1], "Bilingual streaming smoke test failed.")


async def release(client, action, revision, generation, expected=200):
    response = await client.post(
        f"/internal/releases/{action}", json={"revision": revision},
        headers={"X-Release-Generation": str(generation)},
    )
    require(response.status_code == expected, f"{action} returned HTTP {response.status_code}; expected {expected}.")
    return response.json()


async def rehearse():
    revision, revision_source = git_revision()
    async with AsyncExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="managed-inference-")))
        fixture_env = {**os.environ, "FIXTURE_DATASET": str(DATASETS["bilingual-holdout-v1"])}
        config = {
            "initial_revision": "stable", "revisions": [], "code_revision": revision,
            "minimum_en": "1", "minimum_ar": "1", "validation_timeout_seconds": 20,
            "request_timeout_seconds": 3,
        }
        for number, name in enumerate(("stable", "regressed", "next"), start=1):
            _, address = await start_server(
                stack, "rehearsal.protocol_fixture:app", socket.create_server(("127.0.0.1", 0)),
                environment={**fixture_env, "FIXTURE_FAULT": "arabic-citation" if name == "regressed" else ""},
            )
            config["revisions"].append({
                "name": name, "origin": f"http://127.0.0.1:{address[1]}", "served_model": "synthetic-fixture",
                "model_digest": f"sha256:{number:064x}", "runtime_digest": f"sha256:{0:064x}",
            })
        config_path = root / "platform.json"
        config_path.write_text(json.dumps(config))
        app_token, release_token = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
        env = {
            **os.environ, "PLATFORM_CONFIG": str(config_path), "PLATFORM_STATE_DB": str(root / "release.sqlite3"),
            "PLATFORM_AUTH_MODE": "local", "LOCAL_GATEWAY_TOKEN": app_token, "LOCAL_RELEASE_TOKEN": release_token,
        }
        gateway_app = "platform_local.managed_gateway:create_managed_app"
        gateway, address = await start_server(
            stack, gateway_app, socket.create_server(("127.0.0.1", 0)), factory=True, environment=env,
        )
        origin = f"http://127.0.0.1:{address[1]}"
        client, operator = [
            await stack.enter_async_context(httpx.AsyncClient(
                base_url=origin, headers={"Authorization": f"Bearer {token}"}, timeout=25, trust_env=False,
            )) for token in (app_token, release_token)
        ]
        await wait_ready(client, gateway)
        require((await client.get("/internal/releases")).status_code == 401, "Application token can operate releases.")
        require((await operator.get("/metrics")).status_code == 401, "Operator token can read application metrics.")
        await inference(client, "stable")

        rejected = await release(operator, "validate", "regressed", 0, 422)
        require(rejected["validation"]["failed_cases"] == ["holdout-source-01-ar"], "Arabic regression was missed.")
        await release(operator, "promote", "regressed", 1, 409)
        await inference(client, "stable")

        accepted = await release(operator, "validate", "next", 1)
        require(accepted["validation"]["passed"], "Healthy candidate was rejected.")
        await release(operator, "promote", "next", 1, 409)
        await release(operator, "promote", "next", 2)
        await inference(client, "next")

        await stop_process(gateway)
        await asyncio.gather(client.aclose(), operator.aclose())
        restarted, new_address = await start_server(
            stack, gateway_app, socket.create_server(("127.0.0.1", 0)), factory=True, environment=env,
        )
        restarted_origin = f"http://127.0.0.1:{new_address[1]}"
        client, operator = [
            await stack.enter_async_context(httpx.AsyncClient(
                base_url=restarted_origin, headers={"Authorization": f"Bearer {token}"}, timeout=25, trust_env=False,
            )) for token in (app_token, release_token)
        ]
        await wait_ready(client, restarted)
        await inference(client, "next")
        await release(operator, "rollback", "stable", 3)
        await inference(client, "stable")
        audit = (await operator.get("/internal/releases/history")).raise_for_status().json()["events"]
        require([event["action"] for event in audit] == ["validate", "validate", "promote", "rollback"],
                "Durable release history is incomplete.")
        return {
            "environment": "separate-loopback-protocol-fixture-processes",
            "git_revision": revision, "revision_source": revision_source,
            "rejected": rejected["validation"]["scores"],
            "accepted": accepted["validation"]["scores"],
            "revision_after_gateway_restart": "next", "revision_after_rollback": "stable",
            "audit": [{"generation": event["generation"], "action": event["action"]} for event in audit],
        }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(rehearse()), indent=2))
