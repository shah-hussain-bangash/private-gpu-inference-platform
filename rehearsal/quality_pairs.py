"""Re-score English/Arabic pairs in retained exposed traces; no inference or release authority."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from rehearsal.evaluate import DATASETS, load_dataset
from rehearsal.evidence_json import strict_loads
from rehearsal.quality_errors import EXPOSED, analyse as validate_suite, cohort


STATES = ('both_correct','english_only_correct','arabic_only_correct','neither_correct')
VARIANTS = ('task-routed','bilingual-fewshot-v1')


def pair_state(en, ar):
    return {(True,True):STATES[0],(True,False):STATES[1],
            (False,True):STATES[2],(False,False):STATES[3]}[en,ar]


def analyse(suite):
    checked = validate_suite(suite)  # Validate provenance, fixed exposed inventory, all traces/tallies first.
    runs = {(row['dataset'],row['prompt_variant']):row for row in suite['runs']}
    paths = {load_dataset(DATASETS[name])[0]:DATASETS[name] for name in EXPOSED}
    datasets = []
    for entry in checked['datasets']:
        _,digest,cases = load_dataset(paths[entry['dataset']])
        pairs = {}
        for case in cases:
            pairs.setdefault(case['id'].rsplit('-',1)[0],{})[case['language']] = case
        indexed = {variant:{row['id']:row for row in runs[entry['dataset'],variant]['cases']} for variant in VARIANTS}
        counts = {variant:dict.fromkeys(STATES,0) for variant in VARIANTS}
        completion = {variant:{'pairs':len(pairs),'both_requests_completed':0,'pairs_with_incomplete_request':0,
                               'completed_requests':0} for variant in VARIANTS}
        transitions = {state:dict.fromkeys(STATES,0) for state in STATES}
        joint = dict.fromkeys(('both_jointly_correct','recovered_joint_pair','regressed_joint_pair','neither_jointly_correct'),0)
        details = []
        for pair_id,pair in sorted(pairs.items()):
            states = []
            for variant in VARIANTS:
                rows = [indexed[variant][pair[language]['id']] for language in ('en','ar')]
                state = pair_state(*(row['exact_match'] for row in rows))
                states.append(state);counts[variant][state] += 1
                complete = sum(row['outcome']=='completed' for row in rows)
                completion[variant]['completed_requests'] += complete
                completion[variant]['both_requests_completed'] += int(complete==2)
                completion[variant]['pairs_with_incomplete_request'] += int(complete!=2)
            before,after = states
            transitions[before][after] += 1
            label = {(True,True):'both_jointly_correct',(False,True):'recovered_joint_pair',
                     (True,False):'regressed_joint_pair',(False,False):'neither_jointly_correct'}[
                         before=='both_correct',after=='both_correct']
            joint[label] += 1
            if label!='both_jointly_correct':
                details.append({'pair_id':pair_id,'cohort':cohort(pair['en']),
                                'baseline_state':before,'candidate_state':after,'joint_transition':label})
        datasets.append({'dataset':entry['dataset'],'dataset_sha256':digest,'pairs':len(pairs),
            'case_ids':len(cases),'counts_by_variant':counts,'completion_by_variant':completion,
            'state_transitions_baseline_to_candidate':transitions,'joint_transitions':joint,
            'changed_or_not_jointly_correct_pairs':details})
    return {'schema_version':1,'mode':'offline-exposed-bilingual-pair-analysis',
        'source_git_revision':checked['source_git_revision'],'baseline':VARIANTS[0],'candidate':VARIANTS[1],
        'datasets':datasets,'pairs':sum(row['pairs'] for row in datasets),
        'case_ids':sum(row['case_ids'] for row in datasets),'new_model_requests':0,
        'release_authorization':'Not provided by this diagnostic.',
        'limits':['Recomputed retained exposed outputs; no new model-quality samples or inference.',
                  'Pairs follow annotated ID suffix/category/answer equality, not independently verified translation equivalence.',
                  'Both-correct requires strict matches in both languages; incomplete requests remain in denominators and have separate completion counts.',
                  'Equal joint totals can hide recovered and regressed pairs; this is descriptive, not a significance or population-accuracy claim.',
                  'No new quality gate, threshold change, semantic review, frozen candidate replacement or held-out analysis.']}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite',type=Path)
    args = parser.parse_args(argv)
    try:
        raw = args.suite.read_bytes()
        result = analyse(strict_loads(raw))
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        parser.exit(2,'Invalid exposed pair evidence: input could not be verified.\n')
    result['input_report_sha256'] = sha256(raw).hexdigest()
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
