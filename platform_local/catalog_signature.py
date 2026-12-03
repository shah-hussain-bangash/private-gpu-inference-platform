"""Verify platform configuration exported from an approved artifact registry."""

from base64 import b64decode
from pathlib import Path


def verify_catalog(raw: bytes, public_key: Path, signature: str) -> None:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.hazmat.primitives.serialization import load_pem_public_key

    key = load_pem_public_key(public_key.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("The catalog trust anchor must be an Ed25519 public key.")
    try:
        key.verify(b64decode(signature, validate=True), raw)
    except (InvalidSignature, ValueError) as error:
        raise ValueError("The signed catalog does not match the trusted public key.") from error
