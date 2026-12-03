"""Fetch a digest-pinned OCI release catalog and verify its detached Ed25519 signature."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from deploy.render import IMAGE_DIGEST
from platform_local.catalog_signature import verify_catalog
from platform_local.managed_gateway import PlatformConfig


def pull_catalog(reference, trusted_key, destination):
    if not IMAGE_DIGEST.fullmatch(reference):
        raise ValueError("Use a digest-pinned OCI artifact reference.")
    destination = Path(destination)
    with tempfile.TemporaryDirectory() as workspace:
        folder = Path(workspace)
        subprocess.run(["oras", "pull", "--output", str(folder), reference], check=True,
                       capture_output=True, timeout=120)
        files = {}
        for name, maximum in (("platform.json", 2**20), ("catalog.sig", 256)):
            file = folder / name
            if not file.is_file() or file.is_symlink() or file.stat().st_size > maximum:
                raise ValueError("The OCI catalog files are missing or invalid.")
            files[name] = file.read_bytes()
        verify_catalog(files["platform.json"], trusted_key, files["catalog.sig"].decode().strip())
        config = PlatformConfig.model_validate_json(files["platform.json"])
        destination.mkdir(mode=0o700)
        for name, content in files.items():
            with (destination / name).open("xb") as file:
                file.write(content)
    return {"release_code_revision": config.code_revision, "configured_revisions": len(config.revisions)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--public-key", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = pull_catalog(args.reference, args.public_key, args.destination)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Catalog download or verification failed ({type(error).__name__}).\n")
    print("Verified catalog for " + result["release_code_revision"])


if __name__ == "__main__":
    main()
