"""Run the full GPU-free benchmark and serving-restart rehearsal."""

import argparse
import asyncio
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
from contextlib import AsyncExitStack
from pathlib import Path

import httpx

from platform_local.health_watch import watch
from platform_local.incident_journal import IncidentJournal
from platform_local.recovery import observe_recovery, status_code
from platform_local.session import capture


async def stop_process(process):
    if process.returncode is not None:
        return
    try:
        process.terminate()
    except ProcessLookupError:
        pass
    try:
        await asyncio.wait_for(process.wait(), timeout=3)
    except TimeoutError:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        await process.wait()


async def start_server(stack, app, listener, *, factory=False, environment=None):
    with listener:
        address = listener.getsockname()
        fd = listener.fileno()
        command = [sys.executable, "-m", "uvicorn", app, "--fd", str(fd), "--log-level", "error"]
        if factory:
            command.append("--factory")
        process = await asyncio.create_subprocess_exec(*command, env=environment, pass_fds=(fd,))
    stack.push_async_callback(stop_process, process)
    return process, address


async def rehearse(revision, revision_source):
    if os.name != "posix":
        raise ValueError("The loopback rehearsal requires a POSIX host to pass listening sockets.")
    token = secrets.token_urlsafe(24)
    fixture_app = "rehearsal.protocol_fixture:app"
    async with AsyncExitStack() as stack:
        journal_dir = stack.enter_context(tempfile.TemporaryDirectory(prefix="inference-rehearsal-"))
        journal_path = Path(journal_dir) / "incidents.sqlite3"
        journal = IncidentJournal(journal_path)
        upstream, upstream_address = await start_server(
            stack, fixture_app, socket.create_server(("127.0.0.1", 0)),
        )
        gateway_environment = {
            **os.environ,
            "VLLM_ORIGIN": f"http://127.0.0.1:{upstream_address[1]}",
            "VLLM_MODEL": "fixture",
            "VLLM_UPSTREAM_TOKEN": "",
            "LOCAL_GATEWAY_TOKEN": token,
            "GATEWAY_MAX_CONCURRENT": "2",
            "GATEWAY_TIMEOUT_SECONDS": "2",
        }
        gateway, gateway_address = await start_server(
            stack, "platform_local.vllm_backend:create_vllm_app",
            socket.create_server(("127.0.0.1", 0)), factory=True, environment=gateway_environment,
        )
        client = await stack.enter_async_context(httpx.AsyncClient(
            base_url=f"http://127.0.0.1:{gateway_address[1]}",
            headers={"Authorization": f"Bearer {token}"}, timeout=3, trust_env=False,
        ))
        async with asyncio.timeout(10):
            while await status_code(client, "/readyz") != 200:
                if upstream.returncode is not None or gateway.returncode is not None:
                    raise RuntimeError("A local serving process exited before readiness.")
                await asyncio.sleep(0.05)

        session = await capture(
            client, label="loopback-fixture", revision=revision, model_revision="protocol-fixture-v1",
            runtime_revision="separate-loopback-uvicorn-processes", requests=8, concurrency=2,
            warmup=2, gpu_query=None,
        )

        baseline, unready = asyncio.Event(), asyncio.Event()
        signals = {"baseline_inference_completed": baseline, "upstream_unready": unready}
        alert, restored, monitor_stop = asyncio.Event(), asyncio.Event(), asyncio.Event()
        health_events = []

        def signal(name):
            if name in signals:
                signals[name].set()

        def record(event):
            journal.record(event)
            health_events.append(event)
            if event["state"] == "upstream_unready":
                alert.set()
            elif event["event"] == "recovered":
                restored.set()

        async with asyncio.TaskGroup() as group:
            group.create_task(watch(client, stop=monitor_stop, emit=record, interval=0.05))
            observer = group.create_task(observe_recovery(
                client, label="loopback-fixture-restart", timeout=12, interval=0.05,
                announce=lambda message: print(message, file=sys.stderr), on_checkpoint=signal,
            ))
            try:
                async with asyncio.timeout(10):
                    await baseline.wait()
                    await stop_process(upstream)
                    await unready.wait()
                    await alert.wait()
                    IncidentJournal(journal_path, create=False).acknowledge(
                        health_events[-1]["event_id"], "fixture-operator",
                    )
                    await start_server(stack, fixture_app, socket.create_server(upstream_address))
                    await restored.wait()
            finally:
                monitor_stop.set()
        recovery = observer.result()
        incident_journal = IncidentJournal(journal_path, create=False).entries()
        return {
            "schema_version": 1,
            "provenance": "protocol-fixture-no-gpu",
            "revision_source": revision_source,
            "session": session,
            "recovery": recovery,
            "health_events": health_events,
            "incident_journal": incident_journal,
        }


def verified(report):
    return (
        all(
            profile["outcomes"] == {"completed": profile["requests"]}
            and all(group["attempted"] == group["matched"] for group in profile["exact_match"].values())
            for profile in report["session"]["profiles"]
        )
        and report["recovery"]["status"] == "recovered"
        and report["recovery"]["recovery_probe_exact_match"] is True
        and report["recovery"]["gateway_unavailable_polls"] == 0
        and [(event["event"], event["state"]) for event in report["health_events"]]
        == [("unhealthy", "upstream_unready"), ("recovered", "healthy")]
        and [(event["event"], event["acknowledged_by"]) for event in report["incident_journal"]]
        == [("recovered", None), ("unhealthy", "fixture-operator")]
    )


def git_revision():
    try:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL)
        dirty = subprocess.check_output(["git", "status", "--porcelain"], text=True, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ValueError("Run from a Git checkout or supply --revision.") from error
    return revision.strip(), "checkout-with-local-changes" if dirty else "clean-checkout"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", help="Declare a full Git SHA when running outside a checkout.")
    args = parser.parse_args()
    try:
        revision, source = (args.revision, "operator-declared") if args.revision else git_revision()
        report = asyncio.run(rehearse(revision, source))
    except (OSError, RuntimeError, TimeoutError, ValueError, ExceptionGroup) as error:
        parser.exit(1, f"Loopback rehearsal failed: {error}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(not verified(report))


if __name__ == "__main__":
    raise SystemExit(main())
