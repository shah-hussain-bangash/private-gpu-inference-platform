"""Bind legacy managed evaluation inputs/results; not the frozen workstation final gate."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from rehearsal.evaluate import PROMPT_VARIANTS


ROOT=Path(__file__).resolve().parents[1]
PROMPT_VARIANT='baseline'
VALIDATION_MODEL='local-test'
SOURCE_FILES=('rehearsal/evaluate.py','rehearsal/release_gate.py','platform_local/benchmark.py',
              'platform_local/gateway.py','platform_local/vllm_backend.py','platform_local/managed_gateway.py',
              'platform_local/release_evidence.py','platform_local/task_contract.py',
              'platform_local/release_store.py','platform_local/shared_state.py','platform_local/frozen_admission.py',
              'platform_local/worker_manifest.py','rehearsal/worker_manifest.py','rehearsal/model_manifest.py','platform_local/evidence_fence.py','platform_local/process_approval.py',
              'platform_local/vllm_stream.py','rehearsal/evidence_json.py',
              'platform_local/usage_integrity.py','platform_local/workloads.py')


class ReleaseEvidenceChanged(ValueError):
    pass


def canonical_digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def bounded_bytes(path,limit):
    with Path(path).open('rb') as stream:raw=stream.read(limit+1)
    if len(raw)>limit:raise ReleaseEvidenceChanged('Release input exceeds its bounded size.')
    return raw


class EvaluationBinding:
    def __init__(self,dataset_path,dataset_sha256):
        self.dataset_path=Path(dataset_path)
        self.root=ROOT
        self.pinned=self.snapshot()
        if self.pinned['dataset_sha256']!=dataset_sha256:
            raise ReleaseEvidenceChanged('Dataset changed during release initialization.')

    def snapshot(self):
        try:
            prompt=sha256(json.dumps(PROMPT_VARIANTS[PROMPT_VARIANT],sort_keys=True).encode()).hexdigest()
            return dict(schema_version=1,scope='managed-legacy-evaluation-inputs',prompt_variant=PROMPT_VARIANT,
                request_model_alias=VALIDATION_MODEL,
                prompt_rules_sha256=prompt,dataset_sha256=sha256(bounded_bytes(self.dataset_path,4*1024**2)).hexdigest(),
                source_lf_sha256={name:sha256(bounded_bytes(self.root/name,512*1024).replace(b'\r\n',b'\n')).hexdigest()
                                  for name in SOURCE_FILES})
        except (OSError,ValueError,TypeError,KeyError):
            raise ReleaseEvidenceChanged('Release evaluation inputs are unavailable or changed.') from None

    def assert_current(self):
        if self.snapshot()!=self.pinned:
            raise ReleaseEvidenceChanged('Release evaluation inputs changed after initialization.')

    def capture(self,report,revision_fingerprint):
        self.assert_current()
        if (report.get('model')!=self.pinned['request_model_alias'] or report.get('prompt_variant')!=self.pinned['prompt_variant']
                or report.get('prompt_rules_sha256')!=self.pinned['prompt_rules_sha256']
                or report.get('dataset_sha256')!=self.pinned['dataset_sha256']):
            raise ReleaseEvidenceChanged('Evaluation report differs from the pinned inputs.')
        return dict(binding=deepcopy(self.pinned),revision_fingerprint=revision_fingerprint,
                    report_sha256=canonical_digest(report),report=deepcopy(report))

    def report(self,approval,revision_fingerprint):
        self.assert_current()
        try:
            if approval.get('passed') is not True:raise ValueError()
            saved=approval['quality_evidence']
            report=saved['report']
            if (saved['binding']!=self.pinned or saved['revision_fingerprint']!=revision_fingerprint
                    or canonical_digest(report)!=saved['report_sha256']
                    or self.capture(report,revision_fingerprint)!=saved):
                raise ValueError()
            return deepcopy(report)
        except (KeyError,TypeError,ValueError,AttributeError):
            raise ReleaseEvidenceChanged('Approval evaluation evidence is missing or inconsistent.') from None
