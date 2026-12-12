"""Structural coverage and shortcut checks for a fixed synthetic development pack; no model."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from rehearsal.evaluate import load_dataset
from rehearsal.evidence_json import strict_loads
from rehearsal.quality_errors import COHORTS, cohort
from rehearsal.quality_shortcuts import STRATEGIES, predict


ROOT = Path(__file__).resolve().parents[1]
PACK = Path('evaluation/development/bilingual-stress-v1.json')
IDENTITY = 'synthetic-procurement-bilingual-stress-dev-v1'
REVIEW = 'author-only; no owner or independent review recorded'


def analyse(root=ROOT):
    path=Path(root)/PACK
    dataset,digest,cases=load_dataset(path)
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=digest:
        raise ValueError('Development pack changed during capture.')
    document=strict_loads(raw)
    provenance=document.get('provenance',{})
    if (not isinstance(provenance,dict) or dataset!=IDENTITY or provenance.get('stage')!='development-only'
            or provenance.get('evidence_class')!='assistant-authored synthetic cases'
            or provenance.get('label_review')!=REVIEW
            or any(not case['id'].startswith('devstress-') for case in cases)):
        raise ValueError('Require the fixed author-labelled development pack.')
    pairs={case['id'].rsplit('-',1)[0] for case in cases}
    notes=document.get('pair_notes')
    if (not isinstance(notes,list) or len(notes)!=len(pairs)
            or any(not isinstance(row,dict) or not isinstance(row.get('author_rationale'),str)
                   or not row['author_rationale'].strip() for row in notes)
            or {row.get('pair_id') for row in notes}!=pairs):
        raise ValueError('Require one author rationale for each annotated pair.')
    languages={}
    for language in ('en','ar'):
        selected=[case for case in cases if case['language']==language]
        counts=dict(Counter(cohort(case) for case in selected))
        if counts!={'extraction':6,'citation':6,'required_abstention':3,'answerable_abstention_control':3}:
            raise ValueError('Development cohort coverage differs from the authored specification.')
        positions=Counter()
        for case in selected:
            if case['category']!='citation':continue
            labels=re.findall(r'\[(S[0-9]+)\]',case['prompt'])
            if len(labels)!=3 or len(set(labels))!=3 or case['expected'] not in labels:
                raise ValueError('Require three distinct citation labels and one annotated target.')
            positions[('first','middle','last')[labels.index(case['expected'])]]+=1
        if dict(positions)!={'first':2,'middle':2,'last':2}:
            raise ValueError('Annotated citation positions are not balanced.')
        languages[language]={'cases':len(selected),'cohorts':counts,'annotated_citation_positions':dict(positions)}
    shortcuts={}
    for strategy in STRATEGIES:
        outputs={case['id']:predict(case['prompt'],strategy) for case in cases}
        groups={}
        for language in ('en','ar'):
            selected=[case for case in cases if case['language']==language]
            groups[language]={group:{'cases':sum(cohort(case)==group for case in selected),
                'strict_matches':sum(cohort(case)==group and outputs[case['id']]==case['expected'] for case in selected)} for group in COHORTS}
        shortcuts[strategy]={'by_language':groups}
    return {'schema_version':1,'mode':'synthetic-development-coverage-not-semantic-review',
        'dataset':dataset,'dataset_sha256':digest,'case_ids':len(cases),'annotated_pairs':len(pairs),
        'evidence_class':'assistant-authored synthetic development cases','label_review':REVIEW,
        'by_language':languages,'shortcut_diagnostics':shortcuts,
        'deterministic_predictions':len(cases)*len(STRATEGIES),'model_requests':0,
        'baseline_candidate_model_results':'not run','release_authorization':'Not provided by this diagnostic.',
        'limits':['Counts and annotated source positions verify authored structure, not whether evidence supports a label or English-Arabic semantic equivalence.',
                  'The published pack is development data, never fresh independent acceptance data.',
                  'Simple rules receive raw prompt plus strategy only; these predictions are not model scores and poor rule performance does not establish generalisation.',
                  'Rationales are author notes outside model prompts, not independent adjudication.',
                  'The pack is not registered in serving/final/development runner selectors; later model use requires a separate reviewed development plan and viable hardware.',
                  'Frozen corpus, candidate, policy and pending independent review remain unchanged; no inference or promotion occurs.']}


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    try:report=analyse()
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        print('Development coverage inputs could not be verified.',file=sys.stderr)
        return 2
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0  # Structural diagnostic completion is never label approval or model acceptance.


if __name__=='__main__':
    raise SystemExit(main())
