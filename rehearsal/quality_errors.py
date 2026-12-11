"""Diagnose paired exposed synthetic outputs offline; never authorize a release."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from rehearsal.evaluate import DATASETS, PROMPT_VARIANTS, classify_output, load_dataset
from rehearsal.evidence_json import strict_loads
from rehearsal.quality_decision import validate_traced_report


EXPOSED = ('bilingual-v1', 'bilingual-holdout-v1', 'bilingual-workstation-challenge-v1')
COHORTS = ('extraction', 'citation', 'required_abstention', 'answerable_abstention_control')


def cohort(case):
    if case['category'] != 'abstention':
        return case['category']
    return 'required_abstention' if case['expected'] == 'UNKNOWN' else 'answerable_abstention_control'


def error_category(case, row):
    if row['outcome'] != 'completed':
        return 'request_incomplete'
    if row['exact_match']:
        return 'strict_match'
    output = row['synthetic_observed_output'].strip()
    if classify_output(output, case['expected']) == 'recognized_format_variant':
        return 'strict_format_variant'
    if case['expected'] == 'UNKNOWN':
        return 'required_abstention_contract_violation'
    if output == 'UNKNOWN':
        return 'supported_answer_withheld'
    if case['category'] == 'citation':
        return 'wrong_source_id' if re.fullmatch(r'S[0-9]+', output) else 'citation_contract_violation'
    return 'strict_value_mismatch'


def analyse(suite, *, baseline='task-routed', candidate='bilingual-fewshot-v1'):
    if baseline == candidate or baseline not in PROMPT_VARIANTS or candidate not in PROMPT_VARIANTS:
        raise ValueError('Select two distinct known prompt variants.')
    if suite.get('source_unchanged') is not True:
        raise ValueError('Require an unchanged-source paired suite.')
    inventory = {load_dataset(DATASETS[key])[0]: DATASETS[key] for key in EXPOSED}
    runs = {}
    for run in suite['runs']:
        key = (run['dataset'], run['prompt_variant'])
        if key in runs or run['dataset'] not in inventory:
            raise ValueError('Duplicate run or non-exposed dataset; held-out analysis is not supported.')
        runs[key] = run
    result = {'schema_version':1, 'mode':'offline-exposed-paired-error-analysis',
              'source_git_revision':suite['git_revision'], 'source_provenance':suite.get('provenance'),
              'baseline':baseline, 'candidate':candidate, 'datasets':[],
              'release_authorization':'Not provided by this diagnostic.',
              'scope':'Exposed synthetic cases; no new inference, independent sampling or semantic adjudication.'}
    for dataset, path in inventory.items():
        if not any(key[0] == dataset for key in runs):
            continue
        selected = []
        for variant in (baseline, candidate):
            if (dataset, variant) not in runs:
                raise ValueError('Require both variants for each dataset in the suite.')
            run = runs[dataset, variant]
            validate_traced_report(run, dataset_path=path, revision=suite['git_revision'], variant=variant)
            selected.append({row['id']:row for row in run['cases']})
        _, digest, cases = load_dataset(path)
        before, after = selected
        languages = {}
        changed_or_wrong = []
        for language in ('en', 'ar'):
            ids = [case for case in cases if case['language'] == language]
            transitions = Counter(dict.fromkeys(('both_correct','recovered','regressed','both_wrong'), 0))
            grouped = {}
            for name in COHORTS:
                subset = [case for case in ids if cohort(case) == name]
                grouped[name] = {'cases':len(subset)}
                for label, indexed in (('baseline',before), ('candidate',after)):
                    grouped[name][label] = {
                        'completed':sum(indexed[case['id']]['outcome'] == 'completed' for case in subset),
                        'strict_matches':sum(indexed[case['id']]['exact_match'] for case in subset),
                        'diagnostic_counts':dict(sorted(Counter(error_category(case, indexed[case['id']]) for case in subset).items())),
                    }
            for case in ids:
                b, a = before[case['id']], after[case['id']]
                transition = {(True,True):'both_correct', (False,True):'recovered',
                              (True,False):'regressed', (False,False):'both_wrong'}[b['exact_match'],a['exact_match']]
                transitions[transition] += 1
                if transition != 'both_correct':
                    changed_or_wrong.append({'id':case['id'], 'language':language, 'cohort':cohort(case),
                        'transition':transition, 'baseline_error':error_category(case,b), 'candidate_error':error_category(case,a)})
            languages[language] = {'cases':len(ids), 'paired_transitions':dict(transitions), 'cohorts':grouped}
        result['datasets'].append({'dataset':dataset, 'dataset_sha256':digest,
            'case_ids':len(cases), 'english_arabic_pairs':len(cases)//2,
            'by_language':languages, 'changed_or_wrong_cases':changed_or_wrong})
    if not result['datasets']:
        raise ValueError('No exposed comparisons in suite.')
    result['case_ids'] = sum(row['case_ids'] for row in result['datasets'])
    result['english_arabic_pairs'] = result['case_ids']//2
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite', type=Path)
    parser.add_argument('--baseline', choices=tuple(PROMPT_VARIANTS), default='task-routed')
    parser.add_argument('--candidate', choices=tuple(PROMPT_VARIANTS), default='bilingual-fewshot-v1')
    args = parser.parse_args()
    try:
        raw = args.suite.read_bytes()
        result = analyse(strict_loads(raw), baseline=args.baseline, candidate=args.candidate)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        parser.exit(2, 'Invalid exposed quality evidence: input could not be verified.\n')
    result['input_report_sha256'] = sha256(raw).hexdigest()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
