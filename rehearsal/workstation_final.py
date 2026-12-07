"""Final paired quality run. Refuses to start a model while independent label review is pending."""

import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import subprocess

import httpx

from platform_local.gateway import create_app
from platform_local.vllm_backend import VllmBackend
from rehearsal.evaluate import DATASETS, evaluate
from rehearsal.local_acceptance import source_fingerprint
from rehearsal.quality_decision import decision, load_contract, require_review
from rehearsal.workstation_runner import OwnedVllm, TrackedBackend, artifact_manifest
from rehearsal.workstation_provenance import require_baseline_artifacts, require_baseline_runtime, runtime_snapshot


async def run(args):
    # Authorization for the exact reviewed dataset is required BEFORE starting any owned runtime.
    policy, freeze = load_contract()
    review = require_review()
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        raise ValueError("Commit the frozen source and reviewed dataset before the final run.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    report = {"schema_version": 1, "phase": "final-paired-quality", "git_revision": revision,
              "source_sha256": source_fingerprint(), "started_at": datetime.now(timezone.utc).isoformat(),
              "provenance": "real-local-GPU-synthetic-owner-reviewed-heldout-inputs", "label_review": review,
              "settings": {**policy["settings"], "seed": 0, "generation_config": "vllm", "dtype": "float16"},
              "runs": []}
    runtime = OwnedVllm(args.vllm_executable, args.model_dir, args.work_dir, policy["settings"])
    try:
        report["model_files"], report["baseline_artifact_reference"] = await asyncio.to_thread(
            require_baseline_artifacts, args.model_dir)
        report["runtime_before"] = await asyncio.to_thread(runtime_snapshot, args.vllm_executable)
        require_baseline_runtime(report["runtime_before"], report["baseline_artifact_reference"])
        await runtime.start()
        backend = TrackedBackend(VllmBackend(runtime.origin, "private-rehearsal"))
        token = secrets.token_urlsafe(24)
        app = create_app(token, backend, release_token="", timeout_seconds=30, readiness_check=backend.ready)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://local-gateway",
                                     headers={"Authorization": "Bearer " + token}, timeout=40) as client:
            # Alternate variant order between corpora to reduce one fixed ordering bias.
            for index, dataset_key in enumerate(("bilingual-workstation-challenge-v1", "bilingual-heldout-v2")):
                variants = [policy["comparison_baseline"], freeze["candidate"]]
                if index: variants.reverse()
                for variant in variants:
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
        report["execution_status"] = "completed"
    except Exception as error:
        report["execution_status"] = "failed"
        report["failure"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        await runtime.stop()
        # Keep incomplete provenance as an explicit failed gate while retaining the run.
        try:
            if "runtime_before" in report:
                report["model_files_after"] = await asyncio.to_thread(artifact_manifest, args.model_dir)
                report["runtime_after"] = await asyncio.to_thread(runtime_snapshot, args.vllm_executable)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            report["provenance_capture_failure"] = {"type": type(error).__name__}
        report["source_unchanged"] = report["source_sha256"] == source_fingerprint()
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        report["quality_decision"] = decision(report)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vllm-executable", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--work-dir", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args))
    except ValueError as error:
        parser.exit(2, f"Final run blocked: {error}\n")
    return int(result["quality_decision"]["decision"] != "allow-local-quality")


if __name__ == "__main__":
    raise SystemExit(main())
