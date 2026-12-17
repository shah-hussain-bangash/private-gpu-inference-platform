"""Public project-planning metadata; no release, inference or approval authority."""

from copy import deepcopy
from pathlib import Path

from rehearsal.evidence_json import strict_loads


REVIEW_PATH = Path(__file__).resolve().parents[1] / 'evaluation/heldout-review-v2.json'
HELDOUT_SHA256 = 'e3e7b739df6ee42522704f35221ee50c33497078047bdbbc95ccc2858776bbfa'
DOCS = 'https://github.com/shah-hussain-bangash/private-gpu-inference-platform/blob/quality/bilingual-evidence/docs/'
PHASES = (
    dict(id='release-state', title='Release-state reliability', status='Engineering remains', local=True,
         dependency='local', current='Rollback and evidence guards have software and fixture coverage. Default persistent approvals retain a restart/replica failure boundary.',
         remaining='Address or explicitly constrain approval reuse when revocation persistence fails across restart or replicas.',
         next_step='Develop against disposable state with audit-write and restart faults; preserve existing negative controls.',
         prerequisite='A defined persistence/availability policy; no shared-state migration is authorized.',
         document='PROCESS-OWNED-APPROVALS.md', workspace='catalog', action='Open release control'),
    dict(id='network', title='Network reliability', status='Cause unresolved', local=True, dependency='local',
         current='The switchback ConnectTimeout is retained and still blocks its original gate. Diagnostic capture and audit controls are implemented.',
         remaining='Locate the failed connection path and establish a cause before claiming a repair.',
         next_step='Use bounded synthetic diagnostics and matched caller, route and serving evidence.',
         prerequisite='Owned fixtures and per-request evidence; no unchanged retry for a green result.',
         document='SWITCHBACK-FAILURE-CAPTURE.md', workspace='diagnostics', action='Open request diagnostics'),
    dict(id='gpu-supervision', title='GPU supervision', status='Integration and validation pending', local=True,
         dependency='environment', current='CPU ownership and external-monitoring foundations exist. Real-model startup feasibility remains unresolved.',
         remaining='Validate model/descendant ownership, memory budgets, readiness, abort and cleanup together.',
         next_step='Prepare a concrete bounded experiment and reviewed budgets before an authorized startup.',
         prerequisite='Viable existing hardware, confirmed ownership and explicit startup authorization.',
         document='BOUNDED-STARTUP-EXPERIMENT.md', workspace='workstation-evidence', action='Open GPU evidence'),
    dict(id='bilingual', title='Bilingual acceptance', status='Independent review pending', local=False,
         dependency='review', current='The frozen candidate improves the exposed challenge but retains an Arabic abstention regression. Fresh held-out results are pending.',
         remaining='Obtain independent review of all 30 pairs, then compare the baseline and frozen candidate under the agreed policy.',
         next_step='Record reviewer approval or corrections against the exact corpus before final inference.',
         prerequisite='Independent labels, explicit final-run resumption and viable supervised GPU startup.',
         document='ACCEPTANCE-HANDOFF.md', workspace='release-quality', action='Open release quality'),
    dict(id='application', title='Application integration', status='Representative acceptance pending', local=True,
         dependency='environment', current='The known-task API and synthetic document journey exercise permissions, citations and correlated review outcomes.',
         remaining='Validate approved representative documents, actual source permissions/identities and named human-review outcomes.',
         next_step='Continue synthetic adapter checks while preparing an approved application acceptance workload.',
         prerequisite='Authorized documents, source/IAM access, a task-quality policy and independent reviewers.',
         document='NAWA-PILOT-ACCEPTANCE.md', workspace='document-review', action='Open document review'),
    dict(id='deployment-recovery', title='Deployment and recovery', status='Intended-environment validation pending',
         local=False, dependency='environment', current='CPU/Kubernetes and isolated database rehearsals demonstrate scoped controls. They do not establish real-model or full-service recovery.',
         remaining='Demonstrate failing-candidate refusal, eligible promotion, persistence, rollback and distinct recovery scopes with real models.',
         next_step='Prepare the existing-environment acceptance plan with named operators, fault targets and rollback revision.',
         prerequisite='Approved private HTTPS/cluster/identities, verified workers, isolated restore target and monitoring.',
         document='PRODUCTION-READINESS.md', workspace='production-readiness', action='Open acceptance checklist'),
    dict(id='cost', title='Cost validation', status='Matched measurements pending', local=False,
         dependency='environment', current='Comparison tooling exists; no attributable private-serving cost advantage has been demonstrated.',
         remaining='Compare equivalent tasks, quality, workload and measurement windows with attributable consumption or receipts.',
         next_step='Freeze a matched comparison plan and label hardware/energy assumptions as estimates.',
         prerequisite='Approved environment/comparator and budget; no paid comparison is authorized.',
         document='HOSTING-COMPARISON.md', workspace='benchmarks', action='Open benchmarks'),
)


def review_summary(path):
    try:
        with Path(path).open('rb') as stream:
            raw = stream.read(8193)
        if len(raw) > 8192:
            raise ValueError('Oversized metadata.')
        data = strict_loads(raw)
        count = data['reviewed_pair_count']
        if (type(data['schema_version']) is not int or data['schema_version'] != 1
            or data['dataset_sha256'] != HELDOUT_SHA256
            or type(data['required_pair_count']) is not int or data['required_pair_count'] != 30
            or type(count) is not int or not 0 <= count <= 30
            or data['status'] not in ('pending', 'approved', 'rejected')):
            raise ValueError('Invalid metadata.')
        if data['status'] == 'approved' and (count != 30 or not isinstance(data.get('independent_reviewer'), str)
                or not data['independent_reviewer'].strip() or not isinstance(data.get('review_reference'), str)
                or not data['review_reference'].strip()):
            raise ValueError('Incomplete approval metadata.')
        return dict(status=data['status'], reviewed_pairs=count, required_pairs=30)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return dict(status='unavailable', reviewed_pairs=None, required_pairs=30)


def development_plan(review_path=None):
    phases = deepcopy(list(PHASES))
    review = review_summary(REVIEW_PATH if review_path is None else review_path)
    bilingual = next(phase for phase in phases if phase['id'] == 'bilingual')
    if review['status'] == 'approved':
        bilingual['status'] = 'Final evaluation pending'
        bilingual['next_step'] = 'Recorded review does not resume inference. Obtain explicit resumption and satisfy supervised startup prerequisites.'
    elif review['status'] == 'unavailable':
        bilingual['status'] = 'Review metadata unavailable'
    elif review['status'] == 'rejected':
        bilingual['status'] = 'Label corrections required'
    for phase in phases:
        phase['evidence_url'] = DOCS + phase.pop('document')
    return dict(schema_version=1, planning_as_of='2026-12-17', authority='none',
                scope='Project development and acceptance plan; not live serving readiness or a release approval.',
                release_status='blocked', final_evaluation='paused',
                priority='Release-state reliability, then targeted network diagnosis. Label review can proceed in parallel.',
                review=review, phases=phases)
