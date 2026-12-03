"""Create or verify a content manifest for a staged model and its runtime image."""

import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path

from deploy.render import IMAGE_DIGEST


def model_manifest(root: Path, runtime: str) -> dict:
    if not IMAGE_DIGEST.fullmatch(runtime):
        raise ValueError("Use an immutable registry image digest.")
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Model directory must be a staged local directory.")
    records = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Copy model artifacts into a self-contained staging directory.")
        if path.is_file():
            with path.open("rb") as stream:
                records.append({"path": path.relative_to(root).as_posix(), "size": path.stat().st_size,
                                "sha256": file_digest(stream, "sha256").hexdigest()})
        elif not path.is_dir():
            raise ValueError("Model directory contains a non-regular entry.")
    filenames = {record["path"] for record in records}
    if "config.json" not in filenames or not any(path.endswith((".safetensors", ".gguf", ".bin")) for path in filenames):
        raise ValueError("Expected model configuration and at least one weight file.")
    return {"schema_version": 1, "runtime_image": runtime, "artifacts": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--runtime-image", required=True)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--manifest-digest", help="Verify the raw manifest bytes against a signed sha256 digest.")
    args = parser.parse_args()
    if args.manifest_digest and not args.verify:
        parser.error("--manifest-digest requires --verify")
    try:
        observed = model_manifest(args.directory, args.runtime_image)
        if args.verify:
            raw = args.verify.read_bytes()
            if args.manifest_digest and "sha256:" + sha256(raw).hexdigest() != args.manifest_digest:
                parser.exit(1, "Model manifest digest differs from the signed catalog.\n")
            expected = json.loads(raw)
            if observed != expected:
                parser.exit(1, "Model artifact or runtime image differs from the reviewed manifest.\n")
            print("Model artifact manifest verified.")
        else:
            print(json.dumps(observed, indent=2))
    except (OSError, ValueError) as error:
        parser.exit(2, f"Model manifest could not be validated: {error}\n")


if __name__ == "__main__":
    main()
