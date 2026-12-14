"""Offline frozen workstation evidence admission; never generates or approves labels."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from platform_local.release_evidence import SOURCE_FILES, ReleaseEvidenceChanged, bounded_bytes, canonical_digest
from rehearsal.evidence_json import strict_loads
from rehearsal.quality_decision import decision, load_contract, require_review
from rehearsal.report_store import checked_output


ROOT=Path(__file__).resolve().parents[1]
PINS={
    'evaluation/workstation-quality-policy-v1.json':'5e8a01db85f68a75dca99d168984f2df1abaaee93e8bfd7e4d8ff557347121f3',
    'evaluation/candidate-freeze-v1.json':'462d628c6f5bb03c5fbffa34518ede74872c7391564b49925c071d8bc600ed3a',
    'evaluation/bilingual-heldout-v2.json':'e3e7b739df6ee42522704f35221ee50c33497078047bdbbc95ccc2858776bbfa',
    'evaluation/bilingual-workstation-challenge-v1.json':'acc5abb0c5a63fa6fb8e242dc11ea3115e50cbe384d04707c3f6b281e7cec6df',
    'evidence/quality-serving-recovery.json':'59f32a67aa64514fd5056af583512832f2cb96a81ca296e091dd1d69451fcd09',
}
SOURCES=(*SOURCE_FILES,'rehearsal/quality_decision.py','rehearsal/workstation_provenance.py',
         'rehearsal/generation_provenance.py','rehearsal/evidence_json.py')
REQUIRED_GATES=frozenset(('challenge','heldout','source_integrity','label_review_capture','baseline_prompt_identity',
    'generation_observations','baseline_artifacts','inference_settings','baseline_runtime_hardware',
    'runtime_hardware_stability','execution_completed'))
SHA=Annotated[str,Field(pattern=r'^[a-f0-9]{64}$')]


class FrozenRequirement(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True,frozen=True)
    suite_path: str = Field(min_length=1,max_length=1024)
    suite_sha256: SHA
    review_sha256: SHA
    evaluation_git_revision: Annotated[str,Field(pattern=r'^[a-f0-9]{40}$')]
    serving_fingerprint: SHA
    model_manifest_sha256: SHA
    runtime_snapshot_sha256: SHA

    @field_validator('suite_path')
    @classmethod
    def private_path(cls,value):
        if not Path(value).is_absolute():raise ValueError('Absolute private evidence path required.')
        checked_output(value,ROOT)
        return value


class FrozenAdmissionError(ReleaseEvidenceChanged):
    def __init__(self,code):
        self.code=code
        super().__init__(code)


class FrozenAdmission:
    def __init__(self,requirements):
        self.requirements={key:value.model_copy(deep=True) for key,value in requirements.items()}
        self.root=ROOT
        self.sources=self.source_hashes()

    def source_hashes(self):
        return {name:sha256(bounded_bytes(self.root/name,512*1024).replace(b'\r\n',b'\n')).hexdigest() for name in SOURCES}

    def policy_binding(self):
        return dict(mode='frozen-workstation-v1',contract_pins=deepcopy(PINS),verifier_source_lf_sha256=dict(self.sources),
                    requirements={name:spec.model_dump(exclude={'suite_path'}) for name,spec in sorted(self.requirements.items())})

    def admit(self,name,serving_fingerprint):
        spec=self.requirements.get(name)
        if spec is None:raise FrozenAdmissionError('frozen_requirement_missing')
        try:
            if serving_fingerprint!=spec.serving_fingerprint:raise FrozenAdmissionError('frozen_serving_mapping_mismatch')
            if self.source_hashes()!=self.sources:raise FrozenAdmissionError('frozen_verifier_changed')
            for filename,expected in PINS.items():
                if sha256(bounded_bytes(self.root/filename,8*1024**2)).hexdigest()!=expected:
                    raise FrozenAdmissionError('frozen_contract_changed')
            review_raw=bounded_bytes(self.root/'evaluation/heldout-review-v2.json',64*1024)
            if sha256(review_raw).hexdigest()!=spec.review_sha256:raise FrozenAdmissionError('frozen_review_digest_mismatch')
            try:
                strict_loads(review_raw)
                require_review(self.root)
            except (OSError,ValueError,TypeError,KeyError):raise FrozenAdmissionError('frozen_independent_review_pending') from None
            # Review must be approved before a private suite is opened, let alone considered eligible.
            raw=bounded_bytes(spec.suite_path,32*1024**2)
            if sha256(raw).hexdigest()!=spec.suite_sha256:raise FrozenAdmissionError('frozen_suite_digest_mismatch')
            suite=strict_loads(raw)
            if not isinstance(suite,dict) or suite.get('git_revision')!=spec.evaluation_git_revision:
                raise FrozenAdmissionError('frozen_evaluation_revision_mismatch')
            if (not isinstance(suite.get('model_files'),dict) or not isinstance(suite.get('runtime_before'),dict)
                    or canonical_digest(suite['model_files'])!=spec.model_manifest_sha256
                    or canonical_digest(suite['runtime_before'])!=spec.runtime_snapshot_sha256):
                raise FrozenAdmissionError('frozen_model_or_runtime_mapping_mismatch')
            _,freeze=load_contract(self.root)
            result=decision(suite,self.root)
            gates=result.get('gates')
            if (result.get('decision')!='allow-local-quality' or result.get('git_revision')!=spec.evaluation_git_revision
                    or result.get('policy_sha256')!=PINS['evaluation/workstation-quality-policy-v1.json']
                    or result.get('candidate_prompt_sha256')!=freeze['prompt_rules_sha256']
                    or not isinstance(gates,dict) or set(gates)!=REQUIRED_GATES
                    or any(not isinstance(gate,dict) or gate.get('passed') is not True for gate in gates.values())):
                raise FrozenAdmissionError('frozen_quality_or_provenance_blocked')
            # Detect ordinary file drift during replay; not an atomic filesystem/database lease.
            if (bounded_bytes(spec.suite_path,32*1024**2)!=raw
                    or bounded_bytes(self.root/'evaluation/heldout-review-v2.json',64*1024)!=review_raw
                    or any(sha256(bounded_bytes(self.root/filename,8*1024**2)).hexdigest()!=expected for filename,expected in PINS.items())
                    or self.source_hashes()!=self.sources):raise FrozenAdmissionError('frozen_evidence_changed_during_replay')
            return dict(mode='frozen-workstation-v1',suite_sha256=spec.suite_sha256,review_sha256=spec.review_sha256,
                evaluation_git_revision=spec.evaluation_git_revision,serving_fingerprint=serving_fingerprint,
                model_manifest_sha256=spec.model_manifest_sha256,runtime_snapshot_sha256=spec.runtime_snapshot_sha256,
                candidate=freeze['candidate'],candidate_prompt_sha256=freeze['prompt_rules_sha256'],
                policy_sha256=freeze['policy_sha256'],contract_pins=deepcopy(PINS),verifier_source_lf_sha256=dict(self.sources),
                decision_sha256=canonical_digest(result),gates={key:True for key in sorted(REQUIRED_GATES)},
                scope='frozen local-quality evidence; declared serving mapping, not live worker attestation',
                production_acceptance=False)
        except FrozenAdmissionError:raise
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            raise FrozenAdmissionError('frozen_evidence_unavailable_or_invalid') from None

    def replay(self,approval,name,serving_fingerprint):
        current=self.admit(name,serving_fingerprint)
        if approval.get('passed') is not True or approval.get('frozen_evidence')!=current:
            raise FrozenAdmissionError('frozen_approval_evidence_mismatch')
        return current
