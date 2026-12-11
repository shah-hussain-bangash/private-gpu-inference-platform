"""Offline artifact comparison and bounded metadata capture for a final GPU run."""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

from rehearsal.workstation_runner import artifact_manifest


ROOT = Path(__file__).resolve().parents[1]
BASELINE = "evidence/quality-serving-recovery.json"


def baseline_identity(root=ROOT):
    raw = (root / BASELINE).read_bytes()
    report = json.loads(raw)
    return {"reference": BASELINE, "reference_sha256": sha256(raw).hexdigest(),
            "model_files": report["model_files"],
            "runtime": {"vllm": report["vllm_version"], "gpu_inventory": report["hardware"]}}


def require_baseline_artifacts(model_dir, root=ROOT):
    reference = baseline_identity(root)
    observed = artifact_manifest(model_dir)
    if observed != reference["model_files"]:
        raise ValueError("Cached model/tokenizer files differ from the archived baseline; final run blocked.")
    return observed, reference


def require_baseline_runtime(snapshot, reference):
    if (snapshot["packages"]["vllm"] != reference["runtime"]["vllm"]
        or snapshot["gpu_inventory"] != reference["runtime"]["gpu_inventory"]):
        raise ValueError("vLLM version or GPU/driver inventory differs from the baseline; final run blocked.")


def runtime_snapshot(executable):
    # Query the interpreter beside the selected vLLM executable, not this runner's venv.
    interpreter = Path(executable).absolute().with_name("python")
    code = ("import importlib.metadata as m,json,platform; "
            "print(json.dumps({'python':platform.python_version(),"
            "'packages':{k:m.version(k) for k in ('vllm','torch','transformers')}}))")
    packages = json.loads(subprocess.check_output(
        [str(interpreter), "-c", code], text=True, timeout=15, stderr=subprocess.DEVNULL))
    inventory = subprocess.check_output(
        [shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi",
         "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader,nounits"],
        text=True, timeout=15, stderr=subprocess.DEVNULL).strip()
    if not inventory:
        raise ValueError("GPU inventory is empty; final comparison requires observed hardware metadata.")
    return {**packages, "gpu_inventory": inventory,
            "hardware_scope": "Device names, driver and total MiB; no device UUID or isolated allocation claim."}


def final_provenance_gates(suite, policy, root=ROOT):
    reference = baseline_identity(root)
    settings = suite.get("settings", {})
    required_settings = {**policy["settings"], "seed": 0, "generation_config": "vllm", "dtype": "float16"}
    settings_match = isinstance(settings, dict) and all(
        type(settings.get(key)) is type(value) and settings.get(key) == value
        for key, value in required_settings.items())
    before, after = suite.get("runtime_before"), suite.get("runtime_after")
    runtime_complete = (
        isinstance(before, dict)
        and isinstance(before.get("python"), str) and bool(before["python"].strip())
        and isinstance(before.get("gpu_inventory"), str) and bool(before["gpu_inventory"].strip())
        and isinstance(before.get("packages"), dict)
        and all(isinstance(before["packages"].get(key), str) and bool(before["packages"][key].strip())
                for key in ("vllm", "torch", "transformers")))
    execution_complete = (
        all(suite.get(key) == 'completed'
            for key in ('execution_status', 'evaluation_status', 'finalization_status'))
        and suite.get('report_stage') == 'final-attempt'
        and type(suite.get('finalization_failures')) is dict and not suite['finalization_failures']
        and 'failure' not in suite and 'active_evaluation' not in suite)
    return {
        "baseline_artifacts": {"passed": suite.get("baseline_artifact_reference") == reference
                               and suite.get("model_files") == reference["model_files"]
                               and suite.get("model_files_after") == reference["model_files"],
                               "reference": BASELINE, "reference_sha256": reference["reference_sha256"]},
        "inference_settings": {"passed": settings_match},
        "baseline_runtime_hardware": {"passed": bool(runtime_complete
            and before["packages"]["vllm"] == reference["runtime"]["vllm"]
            and before["gpu_inventory"] == reference["runtime"]["gpu_inventory"])},
        "runtime_hardware_stability": {"passed": bool(runtime_complete and before == after)},
        "execution_completed": {"passed": execution_complete},
    }
