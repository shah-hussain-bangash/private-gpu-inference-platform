"""Build an offline worker declaration from verified staged artifacts; no model startup."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

from platform_local.worker_manifest import GenerationProfile, WorkerManifest, canonical_bytes, read_bounded
from rehearsal.evidence_json import strict_loads
from rehearsal.model_manifest import model_manifest


def build_manifest(directory, manifest_path, prompt_path, served_model, generation):
    raw = read_bounded(manifest_path, 16 * 1024 * 1024)
    expected = strict_loads(raw)
    if not isinstance(expected, dict) or not isinstance(expected.get("runtime_image"), str):
        raise ValueError("Invalid model manifest.")
    observed = model_manifest(Path(directory), expected["runtime_image"])
    if canonical_bytes(observed) != canonical_bytes(expected):
        raise ValueError("Staged artifacts differ from the supplied model manifest.")
    filenames = {row["path"] for row in observed["artifacts"]}
    if not {"tokenizer_config.json"} <= filenames or not filenames & {"tokenizer.json", "tokenizer.model"}:
        raise ValueError("Stage tokenizer configuration and tokenizer data with the model.")
    prompt = read_bounded(prompt_path, 1024 * 1024)
    if not prompt or not prompt.decode("utf-8").strip():
        raise ValueError("A nonempty UTF-8 prompt artifact is required.")
    # Re-read the reviewed input after scanning; trusted immutable staging is still required.
    if read_bounded(manifest_path, 16 * 1024 * 1024) != raw:
        raise ValueError("Model manifest changed while verifying staged artifacts.")
    return WorkerManifest(schema_version=1, scope="offline-artifact-verification", served_model=served_model,
        model_manifest_sha256="sha256:" + sha256(raw).hexdigest(), runtime_image=expected["runtime_image"],
        prompt_sha256="sha256:" + sha256(prompt).hexdigest(), generation=GenerationProfile.model_validate(generation))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--model-manifest", type=Path, required=True)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--served-model", required=True)
    parser.add_argument("--generation-profile", type=Path, required=True)
    args = parser.parse_args()
    try:
        generation = strict_loads(read_bounded(args.generation_profile, 65536))
        result = build_manifest(args.directory, args.model_manifest, args.prompt, args.served_model, generation)
    except (OSError, ValueError, TypeError):
        parser.exit(2, "Worker manifest could not be verified. No model was started.\n")
    print(canonical_bytes(result.model_dump()).decode("utf-8"))
    print("Verified offline worker identity: " + result.identity(), file=sys.stderr)


if __name__ == "__main__":
    main()
