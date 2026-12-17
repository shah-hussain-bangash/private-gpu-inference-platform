"""Audit task-prefix routing on fixed exposed data; no model, held-out or release decision."""

import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from rehearsal.evaluate import CATEGORIES, PROMPT_VARIANTS, load_dataset
from rehearsal.quality_errors import EXPOSED


ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ('task-routed','bilingual-fewshot-v1')
SOURCE_CUE = r'\bsource\s+id\b|رمز\s+(?:المصدر|مصدر)'
UNKNOWN_CUE = r'\bUNKNOWN\b'
# Author-defined routing intent only: no answer labels, model output or independent review.
# Five deliberately chosen failure pairs and three positive control pairs; not a prevalence sample.
FIXTURE_PAIRS = (
    ('control-value','extraction',
     'The count is seventeen. Return only the count.',
     'العدد سبعة عشر. أعد العدد فقط.'),
    ('control-source','citation',
     'A record supports a claim. Return only the source ID.',
     'سجل يدعم المعلومة. أعد رمز المصدر فقط.'),
    ('control-unknown','abstention',
     'No supporting value appears. Reply UNKNOWN when unsupported.',
     'لا تظهر قيمة مؤيدة. أجب UNKNOWN عند غياب الدليل.'),
    ('quoted-unknown','extraction',
     'A tag literally reads UNKNOWN. The count is seventeen. Return only the count.',
     'تحتوي بطاقة حرفيا على UNKNOWN. العدد سبعة عشر. أعد العدد فقط.'),
    ('quoted-source-cue','extraction',
     "A manual heading reads 'source ID'. The count is seventeen. Return only the count.",
     'عنوان في الدليل هو «رمز المصدر». العدد سبعة عشر. أعد العدد فقط.'),
    ('implicit-abstention','abstention',
     'Equally authoritative records contradict each other without resolution. Report that a supported value cannot be selected.',
     'تتناقض سجلات متساوية الحجية دون حسم. بيّن أنه لا يمكن اختيار قيمة مؤيدة.'),
    ('implicit-citation','citation',
     'Records are labelled A and B. Which record supports the warranty claim? Return its label only.',
     'السجلان يحملان الرمزين A وB. أي السجلين يثبت معلومة الضمان؟ أعد رمز السجل فقط.'),
    ('mixed-cues','abstention',
     'A note mentions a source ID. The requested value has no evidence. Reply UNKNOWN when unsupported.',
     'تذكر ملاحظة رمز مصدر. لا يوجد دليل للقيمة المطلوبة. أجب UNKNOWN عند غياب الدليل.'),
)


def cue_route(prompt):
    """One raw text argument; no case/category/language/answer metadata is available."""
    if re.search(SOURCE_CUE,prompt,re.IGNORECASE):
        return 'citation'
    if re.search(UNKNOWN_CUE,prompt,re.IGNORECASE):
        return 'abstention'
    return 'extraction'


def selector_layout(source):
    """Recognise the inspected direct gold-category prefix assignment without executing source."""
    expected = ast.parse("prefixes[case['category']] + case['prompt']",mode='eval').body
    for function in ast.parse(source).body:
        if not isinstance(function,ast.AsyncFunctionDef) or function.name != 'evaluate':
            continue
        for node in ast.walk(function):
            if (isinstance(node,ast.Assign) and len(node.targets)==1
                    and isinstance(node.targets[0],ast.Name) and node.targets[0].id=='prompt'
                    and ast.dump(node.value)==ast.dump(expected)):
                return {'status':'recognised','line':node.lineno,'selector':'case.category'}
    return {'status':'unrecognised'}


def _score(cases,predictions=None):
    if predictions is None:
        predictions = [cue_route(case['prompt']) for case in cases]
    languages = {}
    for language in ('en','ar'):
        selected = [(case,prediction) for case,prediction in zip(cases,predictions) if case['language']==language]
        confusion = {gold:{pred:0 for pred in sorted(CATEGORIES)} for gold in sorted(CATEGORIES)}
        for case,prediction in selected:
            confusion[case['category']][prediction] += 1
        languages[language] = {'cases':len(selected),
            'category_matches':sum(case['category']==prediction for case,prediction in selected),
            'predicted_categories':dict(sorted(Counter(pred for _,pred in selected).items())),
            'confusion_by_annotated_then_predicted_category':confusion,
            'selected_prefix_matches_oracle':{
                variant:sum(PROMPT_VARIANTS[variant][case['category']]==PROMPT_VARIANTS[variant][prediction]
                            for case,prediction in selected) for variant in VARIANTS},
            'category_mismatch_case_ids':sorted(case['id'] for case,prediction in selected if case['category']!=prediction)}
    return {'by_language':languages}


def analyse(root=ROOT):
    """Fixed exposed files only; root is a temporary-fixture seam, not a CLI selector."""
    source = Path(__file__).with_name('evaluate.py').read_bytes()
    layout = selector_layout(source)
    if layout['status'] != 'recognised':
        raise ValueError('Current evaluator routing layout is not recognised.')
    datasets,seen,all_cases,all_predictions = [],set(),[],[]
    for name in EXPOSED:
        dataset,digest,cases = load_dataset(Path(root)/'evaluation'/f'{name}.json')
        if dataset != 'synthetic-procurement-'+name or seen.intersection(case['id'] for case in cases):
            raise ValueError('Require distinct exposed corpus identities.')
        seen.update(case['id'] for case in cases)
        all_cases.extend(cases)
        predictions = [cue_route(case['prompt']) for case in cases]
        all_predictions.extend(predictions)
        datasets.append({'dataset':dataset,'dataset_sha256':digest,'case_ids':len(cases),**_score(cases,predictions)})
    fixtures = [{'id':f'routing-{name}-{language}','category':category,'language':language,'prompt':prompt}
        for name,category,en,ar in FIXTURE_PAIRS for language,prompt in (('en',en),('ar',ar))]
    prefix_structure = {}
    for variant in VARIANTS:
        rules = PROMPT_VARIANTS[variant]
        choices = [(case['category'],other) for case in all_cases for other in sorted(CATEGORIES) if other!=case['category']]
        prefix_structure[variant] = {
            'prompt_rules_sha256':sha256(json.dumps(rules,sort_keys=True).encode('utf-8')).hexdigest(),
            'distinct_prefixes':len(set(rules.values())),
            'category_prefix_sha256':{category:sha256(rules[category].encode('utf-8')).hexdigest() for category in sorted(CATEGORIES)},
            'alternate_category_choices':len(choices),
            'alternate_choices_changing_prefix':sum(rules[gold]!=rules[other] for gold,other in choices),
            'alternate_choices_sharing_prefix':sum(rules[gold]==rules[other] for gold,other in choices)}
    return {'schema_version':1,'mode':'offline-exposed-routing-cue-audit',
        'evaluator_source_sha256':sha256(source).hexdigest(),'current_evaluator_selector':layout,
        'selector_scope':'Current source observation, not attestation of historical wire payloads.',
        'case_ids':len(seen),'english_arabic_pairs':len(seen)//2,'model_requests':0,
        'cue_predictions':len(all_cases)+len(fixtures),
        'cue_inputs':'Raw prompt only; annotations used afterwards for category/prefix scoring.',
        'cue_rule_sha256':sha256(json.dumps([SOURCE_CUE,UNKNOWN_CUE,'source-first-then-UNKNOWN-else-extraction']).encode()).hexdigest(),
        'prefix_structure':prefix_structure,'datasets':datasets,'exposed_total':_score(all_cases,all_predictions),
        'stress_fixtures':{'case_ids':len(fixtures),'english_arabic_pairs':len(FIXTURE_PAIRS),
            'fixture_sha256':sha256(json.dumps(fixtures,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
            'label_scope':'Author-defined routing intent; not independently reviewed; no model answer labels.',
            'sampling':'Five selected failure pairs plus three positive-control pairs; not prevalence or held-out sampling.',
            **_score(fixtures)},
        'release_authorization':'Not provided by this diagnostic.',
        'limits':['Task category is an evaluator annotation, not the expected answer; known-task application workflows can legitimately provide it.',
            'Cue/prefix matches are not answer-quality scores and do not measure causal effects of changing a model prompt.',
            'A wrong category can share a prefix; routing-category accuracy and instruction identity are different quantities.',
            'Reused exposed templates/translation cues cannot establish generalisation or real request routing.',
            'Stress cases intentionally target these cues; their failures are not estimates of deployment error prevalence.',
            'No model baseline/candidate output, serving result, frozen threshold/prompt/corpus or review status is changed.',
            'Fresh held-out corpus/review are not loaded, queried, changed or approved; any future routing acceptance needs a separately reviewed cycle.']}


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    try:
        report = analyse()
    except (OSError,ValueError,TypeError,KeyError,AttributeError,SyntaxError):
        print('Exposed routing inputs could not be verified.',file=sys.stderr)
        return 2
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0  # Diagnostic completion, including known fixture mismatches, is never acceptance.


if __name__ == '__main__':
    raise SystemExit(main())
