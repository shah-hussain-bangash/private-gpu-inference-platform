"""Audit the retained December 11 workstation bundle offline; never authorise release."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from rehearsal.quality_decision import decision
from rehearsal.quality_errors import analyse


ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = 'evidence/workstation-provenance-2026-12-11.json'
REPLAY = 'evidence/execution-envelope-replay-2026-12-11.json'
RAW = 'evidence/workstation-serving-2026-12-11.json'
ORIGINAL = 'evidence/workstation-quality-decision-2026-12-11.json'
ERRORS = 'evidence/workstation-quality-errors-2026-12-11.json'
DATA_FILES = {f'evidence/workstation-{name}-2026-12-11.json' for name in (
    'harness', 'postflight', 'preflight', 'quality-decision', 'quality-errors', 'serving', 'verification')}
FROZEN_FILES = {'workstation-quality-policy-v1.json', 'candidate-freeze-v1.json',
                'bilingual-heldout-v2.json', 'heldout-review-v2.json'}
REPLAY_SOURCES = {'rehearsal/workstation_provenance.py', 'tests/test_execution_envelope.py',
                  'tests/test_workstation_provenance.py', 'tests/test_final_report_retention.py'}


def _reject(_value):
    raise ValueError('Invalid JSON evidence.')


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Ambiguous JSON evidence.')
        result[key] = value
    return result


def _read(path):
    value = json.loads(path.read_bytes(), object_pairs_hook=_object, parse_constant=_reject)
    json.dumps(value, allow_nan=False)  # Also reject numeric overflow such as 1e999.
    return value


def _same(left, right):
    encode = lambda value: json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return encode(left) == encode(right)


def _require(condition):
    if not condition:
        raise ValueError('Retained workstation evidence is inconsistent.')


def audit(root=ROOT):
    """Check the curated snapshot against current replay code; root is a test seam."""
    root = Path(root)
    provenance, replay = _read(root/PROVENANCE), _read(root/REPLAY)
    _require(set(provenance['files_sha256']) == DATA_FILES)
    _require(set(provenance['frozen_inputs_sha256']) == FROZEN_FILES)
    _require(set(replay['source_lf_sha256']) == REPLAY_SOURCES)
    for name, digest in provenance['files_sha256'].items():
        _require(sha256((root/name).read_bytes()).hexdigest() == digest)
        _read(root/name)
    for name, digest in provenance['frozen_inputs_sha256'].items():
        _require(sha256((root/'evaluation'/name).read_bytes()).hexdigest() == digest)
        _read(root/'evaluation'/name)
    for name, digest in replay['source_lf_sha256'].items():
        _require(sha256((root/name).read_bytes().replace(b'\r\n', b'\n')).hexdigest() == digest)
    _require(_same(replay['frozen_inputs_sha256'], provenance['frozen_inputs_sha256']))
    _require(_same(replay['prior_gpu_artifacts_sha256'], provenance['files_sha256']))
    raw_digest = sha256((root/RAW).read_bytes()).hexdigest()
    original_digest = sha256((root/ORIGINAL).read_bytes()).hexdigest()
    suite, original = _read(root/RAW), _read(root/ORIGINAL)
    _require(replay['input_report'] == {'path':RAW, 'sha256':raw_digest,
                                      'measurement_revision':suite['git_revision']})
    _require(provenance['raw_report_sha256'] == raw_digest)
    _require(provenance['measurement_git_revision'] == suite['git_revision'])
    _require(replay['original_decision'] == {'path':ORIGINAL, 'sha256':original_digest,
                                          'decision':original['decision']})
    current = decision(suite, root)
    _require(_same(current, replay['current_decision']))
    _require(set(original['gates']) == set(current['gates']))
    changes = {key:{'previous':original['gates'][key], 'current':current['gates'][key]}
               for key in current['gates'] if not _same(original['gates'][key], current['gates'][key])}
    _require(_same(changes, replay['changed_gates']))
    _require(_same(changes, {'execution_completed':{'previous':{'passed':True}, 'current':{'passed':False}}}))
    _require(_same({k:v for k,v in original.items() if k != 'gates'},
                   {k:v for k,v in current.items() if k != 'gates'}))
    errors = analyse(suite)
    errors['input_report_sha256'] = raw_digest
    _require(_same(errors, _read(root/ERRORS)))
    _require(current['decision'] == 'block' and replay['cli_exit_code'] == 1)
    _require(_read(root/'evaluation/heldout-review-v2.json')['status'] == 'pending')
    return {
        'schema_version':1, 'audit_status':'verified', 'release_decision':'block',
        'production_acceptance':'not established',
        'scope':'offline retained December 11 bundle consistency; no model requests, promotion or label approval',
        'measurement_revision':suite['git_revision'],
        'bundle_sha256':{'provenance':sha256((root/PROVENANCE).read_bytes()).hexdigest(),
                         'versioned_replay':sha256((root/REPLAY).read_bytes()).hexdigest()},
        'checks':{'exact_data_files':len(DATA_FILES), 'frozen_inputs':len(FROZEN_FILES),
                  'current_replay_source_files':len(REPLAY_SOURCES),
                  'current_decision_and_gate_delta':'matched', 'paired_error_analysis':'matched'},
        'gates':{key:row['passed'] for key,row in current['gates'].items()},
        'heldout_review':'pending',
        'limits':['Checksums and replay establish consistency, not independent authenticity or acceptance.',
                  'Historical measurement source hashes are retained metadata, not checked against this current checkout.',
                  'This curated pending-review snapshot must be versioned again after compiler/input/review changes.'],
    }


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    try:
        report = audit()
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print(json.dumps({'schema_version':1, 'audit_status':'invalid', 'release_decision':'block',
                          'production_acceptance':'not established',
                          'detail':'Retained workstation evidence could not be verified.'}, indent=2))
        return 2
    print(json.dumps(report, indent=2))
    return 1  # Verified consistency does not turn this blocked snapshot into release approval.


if __name__ == '__main__':
    raise SystemExit(main())
