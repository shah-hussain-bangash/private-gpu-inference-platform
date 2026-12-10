"""Final paired quality run. Refuses to start a model while independent label review is pending."""

import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile

import httpx

from platform_local.gateway import create_app
from platform_local.vllm_backend import VllmBackend
from rehearsal.evaluate import DATASETS, evaluate
from rehearsal.local_acceptance import source_fingerprint
from rehearsal.quality_decision import decision, load_contract, require_baseline_prompt, require_review
from rehearsal.workstation_runner import OwnedVllm, TrackedBackend, artifact_manifest
from rehearsal.workstation_provenance import require_baseline_artifacts, require_baseline_runtime, runtime_snapshot


SOURCE_ROOT = Path(__file__).resolve().parents[1]


def checked_output(output):
    path = Path(output).absolute()
    if path.resolve().is_relative_to(SOURCE_ROOT.resolve()):
        raise ValueError('Keep final reports outside the source checkout to preserve pinned inputs.')
    return path


def write_report(output, report):
    """Replace only a complete flushed report; failed writes preserve the old file."""
    output = Path(output)
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=output.parent,
                prefix=f'.{output.name}.',suffix='.tmp',delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary,output)
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass  # Best effort; never hide the persistence failure.


async def run(args):
    # Authorization for the exact reviewed dataset is required BEFORE starting any owned runtime.
    policy, freeze = load_contract()
    review = require_review()
    baseline_prompt = require_baseline_prompt(policy)
    output = checked_output(args.output)
    if subprocess.check_output(["git", "status", "--porcelain"], text=True, cwd=SOURCE_ROOT).strip():
        raise ValueError("Commit the frozen source and reviewed dataset before the final run.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=SOURCE_ROOT).strip()
    report = {"schema_version": 1, "phase": "final-paired-quality", "git_revision": revision,
              "source_sha256": source_fingerprint(SOURCE_ROOT), "started_at": datetime.now(timezone.utc).isoformat(),
              "provenance": "real-local-GPU-synthetic-owner-reviewed-heldout-inputs", "label_review": review,
              "baseline_prompt_reference":baseline_prompt,
              "settings": {**policy["settings"], "seed": 0, "generation_config": "vllm", "dtype": "float16"},
              "runs": [], "execution_status":"running", "evaluation_status":"not-started",
              "report_stage":"pre-start", "quality_decision":{"decision":"block",
                  "gates":{"runner_incomplete":{"passed":False}},"production_acceptance":"not established"}}
    runtime, pending_error = None, None
    step = 'report-preflight'
    try:
        write_report(output,report)
        step = 'source-recheck'
        if report['source_sha256'] != source_fingerprint(SOURCE_ROOT):
            raise ValueError('Source changed during report preflight; runtime startup blocked.')
        report['report_preflight'] = {'passed':True}
        step = 'runtime-construction'
        runtime = OwnedVllm(args.vllm_executable, args.model_dir, args.work_dir, policy["settings"])
        step = 'artifact-preflight'
        report["model_files"], report["baseline_artifact_reference"] = await asyncio.to_thread(
            require_baseline_artifacts, args.model_dir)
        step = 'runtime-preflight'
        report["runtime_before"] = await asyncio.to_thread(runtime_snapshot, args.vllm_executable)
        require_baseline_runtime(report["runtime_before"], report["baseline_artifact_reference"])
        step = 'model-startup'
        await runtime.start()
        step = 'evaluation'
        report['evaluation_status'] = 'running'
        backend = TrackedBackend(VllmBackend(runtime.origin, "private-rehearsal"),
                                 context_tokens=policy['settings']['context_tokens'])
        token = secrets.token_urlsafe(24)
        app = create_app(token, backend, release_token="", timeout_seconds=30, readiness_check=backend.ready)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://local-gateway",
                                     headers={"Authorization": "Bearer " + token}, timeout=40) as client:
            # Alternate variant order between corpora to reduce one fixed ordering bias.
            for index, dataset_key in enumerate(("bilingual-workstation-challenge-v1", "bilingual-heldout-v2")):
                variants = [policy["comparison_baseline"], freeze["candidate"]]
                if index: variants.reverse()
                for variant in variants:
                    report['active_evaluation'] = {'dataset':dataset_key,'prompt_variant':variant}
                    backend.observations.clear()
                    measured = await evaluate(client, label=f"final-{variant}-{dataset_key}", revision=revision,
                        environment="gpu-model-synthetic", trace=True, max_output_tokens=16,
                        dataset_path=DATASETS[dataset_key], prompt_variant=variant)
                    if len(measured["cases"]) != len(backend.observations):
                        raise ValueError("Generation observations do not match the case inventory.")
                    for case, observation in zip(measured["cases"], backend.observations):
                        case["generation"] = observation
                    report["runs"].append(measured)
                    print(variant, dataset_key, measured["by_language"], flush=True)
        report.pop('active_evaluation',None)
        report['evaluation_status'] = 'completed'
        report["execution_status"] = "completed"
    except (Exception, asyncio.CancelledError) as error:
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
            if isinstance(pending_error,asyncio.CancelledError):
                report['execution_status'] = 'cancelled'
            else:
                report['execution_status'] = 'failed'
        if runtime is not None:
            try:
                await runtime.stop()
            except (Exception,asyncio.CancelledError) as error:
                failed('runtime_stop',error)
        if 'runtime_before' in report:
            try:
                report["model_files_after"] = await asyncio.to_thread(artifact_manifest, args.model_dir)
            except (Exception,asyncio.CancelledError) as error:
                failed('model_files_after',error)
            try:
                report["runtime_after"] = await asyncio.to_thread(runtime_snapshot, args.vllm_executable)
            except (Exception,asyncio.CancelledError) as error:
                failed('runtime_after',error)
        try:
            report['source_unchanged'] = report['source_sha256'] == source_fingerprint(SOURCE_ROOT)
        except Exception as error:
            report['source_unchanged'] = False
            failed('source_fingerprint',error)
        report['finalization_failures'] = failures
        report['finalization_status'] = 'failed' if failures else 'completed'
        report['report_stage'] = 'final-attempt'
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        try:
            report['quality_decision'] = decision(report)
        except Exception as error:
            failed('quality_decision',error)
            report['finalization_status'] = 'failed'
            report['quality_decision'] = {'decision':'block','gates':{'decision_evidence':{'passed':False}},
                                        'production_acceptance':'not established'}
        # Never publish an allowance for an incomplete runner, even if decision code changes.
        if report['execution_status'] != 'completed' or failures:
            report['quality_decision']['decision'] = 'block'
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
    parser.add_argument("--output", required=True, type=Path,
                        help='Unique report path outside the checkout; a blocked checkpoint is saved before startup.')
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args))
    except (KeyboardInterrupt,asyncio.CancelledError):
        parser.exit(130, 'Final run cancelled; inspect any retained report and its revision/time.\n')
    except Exception as error:
        parser.exit(2, f'Final run blocked or failed ({type(error).__name__}); inspect review/preflight metadata and any retained report.\n')
    return int(result["quality_decision"]["decision"] != "allow-local-quality")


if __name__ == "__main__":
    raise SystemExit(main())
