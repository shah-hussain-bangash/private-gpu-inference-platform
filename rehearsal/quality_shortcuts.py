"""Measure simple prompt-only shortcuts on exposed corpora; never authorise release."""

import argparse
import json
from pathlib import Path
import re
from unicodedata import decimal

from rehearsal.evaluate import load_dataset
from rehearsal.quality_errors import COHORTS, EXPOSED, cohort


ROOT = Path(__file__).resolve().parents[1]
STRATEGIES = ('always_unknown', 'first_digit_run', 'last_digit_run',
              'first_bracketed_source', 'last_bracketed_source')


def predict(prompt, strategy):
    """Only prompt text is supplied: no category, expected label, case ID or language."""
    if strategy not in STRATEGIES:
        raise ValueError('Unknown diagnostic strategy.')
    if strategy == 'always_unknown':
        return 'UNKNOWN'
    if 'digit_run' in strategy:
        values = [''.join(str(decimal(char)) for char in value) for value in re.findall(r'\d+', prompt)]
    else:
        values = re.findall(r'\[(S[0-9]+)\]', prompt)
    if not values:
        return ''  # Missing tokens do not manufacture an UNKNOWN prediction.
    return values[0] if strategy.startswith('first_') else values[-1]


def _score(cases, outputs):
    return {'cases':len(cases),
            'strict_matches':sum(outputs[case['id']] == case['expected'] for case in cases),
            'unknown_outputs':sum(outputs[case['id']] == 'UNKNOWN' for case in cases),
            'empty_outputs':sum(outputs[case['id']] == '' for case in cases)}


def analyse(root=ROOT):
    """Fixed exposed inventory only; root is a temporary-fixture seam, not a CLI option."""
    datasets = []
    seen = set()
    for name in EXPOSED:
        dataset, digest, cases = load_dataset(Path(root)/'evaluation'/f'{name}.json')
        if dataset != f'synthetic-procurement-{name}' or seen.intersection(case['id'] for case in cases):
            raise ValueError('Require distinct exposed corpus identities.')
        seen.update(case['id'] for case in cases)
        strategies = {}
        for strategy in STRATEGIES:
            outputs = {case['id']:predict(case['prompt'], strategy) for case in cases}
            languages = {}
            for language in ('en', 'ar'):
                selected = [case for case in cases if case['language'] == language]
                languages[language] = {**_score(selected, outputs),
                    'cohorts':{group:_score([case for case in selected if cohort(case) == group], outputs)
                               for group in COHORTS},
                    'matched_case_ids':sorted(case['id'] for case in selected
                                              if outputs[case['id']] == case['expected'])}
            strategies[strategy] = {'by_language':languages}
        datasets.append({'dataset':dataset, 'dataset_sha256':digest,
                         'case_ids':len(cases), 'english_arabic_pairs':len(cases)//2,
                         'strategies':strategies})
    return {
        'schema_version':1, 'mode':'offline-exposed-shortcut-diagnostic',
        'case_ids':len(seen), 'english_arabic_pairs':len(seen)//2,
        'deterministic_predictions':len(seen)*len(STRATEGIES), 'model_requests':0,
        'prediction_inputs':['raw prompt text only; no evaluator-added category prefix'],
        'scoring':'Exact output equality with existing labels; no format relaxation.',
        'datasets':datasets, 'release_authorization':'Not provided by this diagnostic.',
        'limits':[
            'These exposed synthetic examples were used for development; they are not independent acceptance data.',
            'A digit run can come from a record ID, source ID, instruction or one part of a decimal; no field reasoning occurs.',
            'Source shortcuts select first/last bracketed ASCII S-number labels without checking evidential support.',
            'Empty cohorts have zero cases and cannot establish quality; repeated predictions add no independent examples.',
            'These hand-chosen shortcuts are not a complete contamination, leakage or statistical generalisation audit.',
            'Task categories and gold labels are used only for scoring/cohort reporting, never supplied to predictors.',
            'Fresh held-out corpus/review are not loaded, evaluated, changed or approved.'
        ]
    }


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    try:
        report = analyse()
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print(json.dumps({'schema_version':1, 'diagnostic_status':'invalid',
                          'release_authorization':'Not provided by this diagnostic.',
                          'detail':'Exposed shortcut inputs could not be verified.'}))
        return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0  # Diagnostic completion is not quality approval.


if __name__ == '__main__':
    raise SystemExit(main())
