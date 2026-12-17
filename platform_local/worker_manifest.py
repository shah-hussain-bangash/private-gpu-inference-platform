"""Strict offline worker declaration contract; not loaded-artifact attestation."""
from hashlib import sha256
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from deploy.render import IMAGE_DIGEST
from rehearsal.evidence_json import strict_loads
from rehearsal.report_store import checked_output

Digest = Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
ROOT = Path(__file__).resolve().parents[1]


def read_bounded(path, limit):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Worker manifest input exceeds its byte limit.")
    return raw


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


class GenerationProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)
    context_window_tokens: int = Field(ge=1, le=1048576)
    max_output_tokens: int = Field(ge=1, le=128)
    temperature: float = Field(ge=0, le=2)
    top_p: float = Field(gt=0, le=1)
    seed: int = Field(ge=0, le=2147483647)

    @model_validator(mode="after")
    def output_fits_context(self):
        if self.max_output_tokens > self.context_window_tokens:
            raise ValueError("Output limit must fit the declared context window.")
        return self

    def check_request(self, request):
        if (request.max_tokens > self.max_output_tokens or request.temperature != self.temperature
                or request.top_p != self.top_p):
            raise ValueError("Request differs from the pinned worker generation profile.")


class WorkerManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    schema_version: Literal[1]
    scope: Literal["offline-artifact-verification"]
    served_model: str = Field(min_length=1, max_length=200, pattern=r"^[^\s]+$")
    model_manifest_sha256: Digest
    runtime_image: str = Field(max_length=512)
    prompt_sha256: Digest
    generation: GenerationProfile

    @field_validator("schema_version", mode="before")
    @classmethod
    def integer_schema(cls, value):
        if type(value) is not int:
            raise ValueError("Worker manifest schema version must be an integer.")
        return value

    @field_validator("runtime_image")
    @classmethod
    def immutable_image(cls, value):
        if not IMAGE_DIGEST.fullmatch(value):
            raise ValueError("Use an immutable runtime image digest.")
        return value

    def identity(self):
        return "sha256:" + sha256(canonical_bytes(self.model_dump())).hexdigest()

    def check_catalog(self, revision, *, context_window_tokens, max_output_tokens):
        if (self.served_model != revision.served_model or self.model_manifest_sha256 != revision.model_digest
                or self.runtime_image.split("@", 1)[1] != revision.runtime_digest
                or self.generation.context_window_tokens != context_window_tokens
                or max_output_tokens > self.generation.max_output_tokens):
            raise ValueError("Worker manifest differs from the configured serving revision/profile.")


class WorkerManifestRef(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    path: str = Field(min_length=1, max_length=1024)

    @field_validator("path")
    @classmethod
    def private_absolute_path(cls, value):
        if not Path(value).is_absolute():
            raise ValueError("Use an absolute private worker manifest path.")
        checked_output(value, ROOT)
        return value

    def load(self, identity):
        manifest = WorkerManifest.model_validate(strict_loads(read_bounded(self.path, 65536)))
        if manifest.identity() != identity:
            raise ValueError("Worker manifest identity differs from its configured pin.")
        return manifest
