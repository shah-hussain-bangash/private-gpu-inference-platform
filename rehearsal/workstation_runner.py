"""Reproducible, local-only real-model development comparison on an owned vLLM process."""

import argparse
import asyncio
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
from time import monotonic

import httpx

from platform_local.gateway import create_app
from platform_local.vllm_backend import VllmBackend
from rehearsal.evaluate import DATASETS, PROMPT_VARIANTS, evaluate
from rehearsal.local_acceptance import source_fingerprint
from rehearsal.report_store import checked_output, write_report
from rehearsal.workstation_metadata import capture_metadata


SOURCE_ROOT = Path(__file__).resolve().parents[1]
OWNED_TERM_WAIT_SECONDS = 30
OWNED_KILL_WAIT_SECONDS = 10


class TrackedBackend:
    def __init__(self, backend, context_tokens=1024):
        self.backend = backend
        self.context_tokens = context_tokens
        self.observations = []

    async def ready(self):
        return await self.backend.ready()

    async def __call__(self, request):
        prompt_tokens = await self.backend.count_prompt_tokens(request)
        if prompt_tokens + request.max_tokens > self.context_tokens:
            raise ValueError("Prompt and reserved output exceed the fixed workstation context.")
        settings = {'max_tokens':request.max_tokens,'temperature':request.temperature,
                    'top_p':request.top_p,'context_tokens':self.context_tokens}
        try:
            async for delta in self.backend(request):
                yield delta
        finally:
            self.observations.append({"prompt_tokens": prompt_tokens,
                                      "request_settings":settings,
                                      "usage":dict(request._usage) if isinstance(request._usage,dict) else None,
                                      "finish_reason": request._finish_reason if request._usage else None})


class OwnedVllm:
    def __init__(self, executable, model, work_dir, settings):
        self.executable = Path(executable).resolve()
        self.model = Path(model).resolve()
        self.work_dir = Path(work_dir).resolve()
        self.settings = settings
        self.process = None
        self.log = None
        self.port = None
        self.starts = 0
        self._starting = False
        self._stopping = False
        self._spawn_task = None

    @property
    def origin(self):
        return f"http://127.0.0.1:{self.port}"

    async def start(self):
        if self._starting or self._stopping or self._spawn_task is not None or self.process is not None or self.log is not None:
            raise RuntimeError('Runtime already owns an attempt or a lifecycle operation is in progress; stop it before restarting.')
        self._starting = True
        try:
            await self._start()
        finally:
            self._starting = False

    async def _start(self):
        self.work_dir.mkdir(parents=True, exist_ok=True)
        if self.port is None:
            with socket.create_server(("127.0.0.1", 0)) as listener:
                self.port = listener.getsockname()[1]
        cache = self.work_dir / "cache"
        cache.mkdir(exist_ok=True)
        env = {**os.environ, "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
               "VLLM_NO_USAGE_STATS": "1", "DO_NOT_TRACK": "1", "XDG_CACHE_HOME": str(cache),
               "CUDA_CACHE_PATH": str(cache / "cuda"), "TRITON_CACHE_DIR": str(cache / "triton"),
               "VLLM_CACHE_ROOT": str(cache / "vllm"), "TMPDIR": "/tmp"}
        self.starts += 1
        self.log = (self.work_dir / f"vllm-start-{self.starts}.log").open("x", encoding="utf-8")
        command = [str(self.executable), "serve", str(self.model), "--served-model-name", "private-rehearsal",
                   "--host", "127.0.0.1", "--port", str(self.port), "--max-model-len", str(self.settings["context_tokens"]),
                   "--max-num-seqs", str(self.settings["max_sequences"]), "--gpu-memory-utilization",
                   str(self.settings["gpu_memory_utilization"]), "--enforce-eager", "--dtype", "float16",
                   "--generation-config", "vllm", "--seed", "0"]
        self._spawn_task = asyncio.create_task(self._capture_spawn(command,env))
        try:
            await self._adopt_spawn()
        except Exception:
            self._spawn_task = None  # The caller observed the factory failure; stop still closes the attempt log.
            raise
        started = monotonic()
        async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
            while monotonic() - started < 240:
                if self.process.returncode is not None:
                    raise RuntimeError("Owned vLLM process exited; inspect the local startup log.")
                try:
                    response = await client.get(self.origin + "/v1/models")
                    if response.is_success and any(item.get("id") == "private-rehearsal" for item in response.json()["data"]):
                        print(f"Owned vLLM ready in {monotonic() - started:.1f}s", flush=True)
                        return
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(.5)
        raise TimeoutError("Owned vLLM startup exceeded 240 seconds.")

    async def _capture_spawn(self, command, env):
        # Retain late errors as data so a cancelled shield does not emit their
        # raw messages through the event-loop exception handler.
        try:
            process = await asyncio.create_subprocess_exec(
                *command,env=env,stdout=self.log,stderr=self.log,start_new_session=True)
            return process,None
        except (Exception,asyncio.CancelledError) as error:
            return None,error

    async def _adopt_spawn(self):
        process,error = await asyncio.shield(self._spawn_task)
        if error is not None:
            raise error
        self.process = process
        self._spawn_task = None

    async def stop(self):
        if self._starting or self._stopping:
            raise RuntimeError('Runtime lifecycle operation is in progress; await or cancel and await it before stopping.')
        self._stopping = True
        try:
            await self._stop()
        finally:
            self._stopping = False

    async def _stop(self):
        if self._spawn_task is not None:
            # Caller cancellation cannot discard child creation. Adopt its eventual
            # handle before signalling; cancellation/factory failure retains the task.
            await self._adopt_spawn()
        if self.process is not None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            if self.process.returncode is None:
                try:
                    await asyncio.wait_for(self.process.wait(), OWNED_TERM_WAIT_SECONDS)
                except TimeoutError:
                    try:
                        os.killpg(self.process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass  # Group disappearance is not proof the child has been reaped.
                    await asyncio.wait_for(self.process.wait(), OWNED_KILL_WAIT_SECONDS)
            self.process = None
        if self.log:
            self.log.close()
            self.log = None


def artifact_manifest(model):
    files = []
    for path in sorted(Path(model).glob("*")):
        if path.is_file() and (path.suffix in {".json", ".safetensors"} or path.name in {"merges.txt", "vocab.json"}):
            with path.open("rb") as stream:
                digest = file_digest(stream, "sha256").hexdigest()
            files.append({"name": path.name, "bytes": path.stat().st_size, "sha256": digest})
    if not any(item["name"].endswith(".safetensors") for item in files):
        raise ValueError("A complete cached safetensors model is required; downloads are disabled.")
    return files


DEVELOPMENT_DATASETS = ('bilingual-v1', 'bilingual-holdout-v1', 'bilingual-workstation-challenge-v1')


def development_plan(args):
    """Validate the complete exposed-data plan before metadata or runtime work."""
    plan = []
    for name, allowed in (('variants', PROMPT_VARIANTS), ('datasets', DEVELOPMENT_DATASETS)):
        values = getattr(args, name, None)
        if (not isinstance(values, (list, tuple)) or not values
            or any(not isinstance(value, str) or value not in allowed for value in values)
            or len(set(values)) != len(values)):
            raise ValueError('Development plan requires unique known variants and exposed datasets.')
        plan.append(tuple(values))
    return tuple(plan)


async def development(args):
    variants, datasets = development_plan(args)
    output = checked_output(args.output, SOURCE_ROOT)
    policy_path = SOURCE_ROOT / "evaluation/workstation-quality-policy-v1.json"
    policy_bytes = policy_path.read_bytes()
    policy = json.loads(policy_bytes)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=SOURCE_ROOT).strip()
    report = {"schema_version": 1, "phase": "development", "provenance": "real-gpu-model-synthetic-development-and-regression-inputs",
              "started_at": datetime.now(timezone.utc).isoformat(), "git_revision": revision,
              "source_sha256": source_fingerprint(SOURCE_ROOT), "policy_sha256": sha256(policy_bytes).hexdigest(),
              "settings": {**policy["settings"], "seed": 0, "generation_config": "vllm", "dtype": "float16"},
              "runs": [], "heldout_status": "not accessed; independent label review required",
              "execution_status":"running", "evaluation_status":"not-started", "report_stage":"pre-start"}
    runtime, pending_error = None, None
    step = 'report-preflight'
    try:
        write_report(output,report)
        step = 'source-recheck'
        if report['source_sha256'] != source_fingerprint(SOURCE_ROOT):
            raise ValueError('Source changed during report preflight; runtime startup blocked.')
        step = 'hardware-capture'
        report['hardware'] = capture_metadata([shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi",
            "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader,nounits"])
        step = 'runtime-construction'
        runtime = OwnedVllm(args.vllm_executable, args.model_dir, args.work_dir, policy["settings"])
        step = 'artifact-preflight'
        report["model_files"] = await asyncio.to_thread(artifact_manifest, args.model_dir)
        step = 'model-startup'
        await runtime.start()
        step = 'evaluation'
        report['evaluation_status'] = 'running'
        backend = TrackedBackend(VllmBackend(runtime.origin, "private-rehearsal"))
        token = secrets.token_urlsafe(24)
        app = create_app(token, backend, release_token="", timeout_seconds=30, readiness_check=backend.ready)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://local-gateway",
                                     headers={"Authorization": "Bearer " + token}, timeout=40) as client:
            for variant in variants:
                for dataset in datasets:
                    report['active_evaluation'] = {'dataset':dataset,'prompt_variant':variant}
                    step = 'evaluation'
                    backend.observations.clear()
                    result = await evaluate(client, label=f"development-{variant}-{dataset}", revision=revision,
                        environment="gpu-model-synthetic", trace=True, max_output_tokens=policy["settings"]["max_output_tokens"],
                        dataset_path=DATASETS[dataset], prompt_variant=variant)
                    if len(backend.observations) != len(result["cases"]):
                        raise ValueError("Generation observations do not match the serial case inventory.")
                    for case, observation in zip(result["cases"], backend.observations):
                        case["generation"] = observation
                    report["runs"].append(result)
                    report.pop('active_evaluation',None)
                    step = 'report-checkpoint'
                    write_report(output,report)
                    print(variant, dataset, result["by_language"], flush=True)
        report["execution_status"] = "completed"
        report['evaluation_status'] = 'completed'
    except (Exception,asyncio.CancelledError) as error:
        pending_error = error
        report['execution_status'] = 'cancelled' if isinstance(error,asyncio.CancelledError) else 'failed'
        if report['evaluation_status'] == 'running':
            report['evaluation_status'] = report['execution_status']
        report['failure'] = {'type':type(error).__name__,'step':step}
    finally:
        failures = {}
        def failed(phase,error):
            nonlocal pending_error
            failures[phase] = {'type':type(error).__name__}
            if pending_error is None or isinstance(error,asyncio.CancelledError):
                pending_error = error
            report['execution_status'] = 'cancelled' if isinstance(pending_error,asyncio.CancelledError) else 'failed'
        if runtime is not None:
            try:
                await runtime.stop()
            except (Exception,asyncio.CancelledError) as error:
                failed('runtime_stop',error)
        try:
            report['source_unchanged'] = report['source_sha256'] == source_fingerprint(SOURCE_ROOT)
        except Exception as error:
            report['source_unchanged'] = False
            failed('source_fingerprint',error)
        report['finalization_failures'] = failures
        report['finalization_status'] = 'failed' if failures else 'completed'
        report['report_stage'] = 'final-attempt'
        report['finished_at'] = datetime.now(timezone.utc).isoformat()
        try:
            write_report(output,report)
        except Exception as error:
            if isinstance(pending_error,asyncio.CancelledError):
                raise pending_error from error
            if pending_error is not None and pending_error is not error:
                raise error from pending_error
            raise
    if pending_error is not None:
        raise pending_error
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vllm-executable", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--variants", nargs="+", choices=tuple(PROMPT_VARIANTS), default=["task-routed", "procurement-bilingual"])
    parser.add_argument("--datasets", nargs="+", choices=DEVELOPMENT_DATASETS,
                        default=["bilingual-v1", "bilingual-workstation-challenge-v1"])
    args = parser.parse_args()
    try:
        report = asyncio.run(development(args))
    except (KeyboardInterrupt,asyncio.CancelledError):
        parser.exit(130, 'Development run cancelled; inspect any retained report and its revision/time.\n')
    except Exception as error:
        parser.exit(2, f'Development run blocked or failed ({type(error).__name__}); inspect preflight and any retained report.\n')
    return int(not report["source_unchanged"])


if __name__ == "__main__":
    raise SystemExit(main())
