"""Compare recorded exposed quality repeats offline; no inference or release authorization."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from rehearsal.evidence_json import strict_loads
from rehearsal.quality_errors import analyse as validate_suite


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ('quality-serving-recovery.json','workstation-serving-2026-12-11.json')
SETTINGS = ('model','quantisation','model_revision','temperature','top_p','max_output_tokens',
            'context_tokens','max_sequences','gpu_memory_utilization','eager','seed','generation_config','dtype')
ARTIFACTS = {'config.json','generation_config.json','merges.txt','model.safetensors',
             'tokenizer.json','tokenizer_config.json','vocab.json'}
PLATFORM = ('hardware','vllm_version','gateway_transport')
VARIANTS = ('task-routed','bilingual-fewshot-v1')


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def relation(left,right,key):
    if key not in left or key not in right:
        return 'missing-both' if key not in left and key not in right else 'missing-reference' if key not in left else 'missing-repeat'
    return 'match' if type(left[key]) is type(right[key]) and canonical(left[key])==canonical(right[key]) else 'different'


def settings(suite):
    values = suite.get('settings',{})
    if not isinstance(values,dict): raise ValueError('Invalid comparison metadata.')
    integers = {'max_output_tokens','context_tokens','max_sequences','seed'}
    numbers = {'temperature','top_p','gpu_memory_utilization'}
    for key in SETTINGS:
        if key not in values: continue
        value = values[key]
        valid = (type(value) is bool if key=='eager' else type(value) is int if key in integers
                 else type(value) in (int,float) if key in numbers else isinstance(value,str) and bool(value.strip()))
        if not valid: raise ValueError('Invalid comparison metadata.')
    return values


def artifacts(suite):
    if 'model_files' not in suite: return None
    rows = suite['model_files']
    if not isinstance(rows,list): raise ValueError('Invalid artifact inventory.')
    result = {}
    for row in rows:
        if (not isinstance(row,dict) or set(row)!={'name','bytes','sha256'}
                or not isinstance(row['name'],str) or row['name'] not in ARTIFACTS or row['name'] in result
                or type(row['bytes']) is not int or row['bytes']<=0
                or not isinstance(row['sha256'],str) or not re.fullmatch(r'[0-9a-f]{64}',row['sha256'])):
            raise ValueError('Invalid artifact inventory.')
        result[row['name']] = {'bytes':row['bytes'],'sha256':row['sha256']}
    return result


def compare_suites(reference,repeat):
    checked = [validate_suite(suite) for suite in (reference,repeat)]
    inventories = []
    for suite,check in zip((reference,repeat),checked):
        indexed = {(row['dataset'],row['prompt_variant']):row for row in suite['runs']}
        expected = {(entry['dataset'],variant) for entry in check['datasets'] for variant in VARIANTS}
        if len(check['datasets'])!=3 or set(indexed)!=expected:
            raise ValueError('Require all three exposed corpora and both fixed variants.')
        if not isinstance(suite.get('source_sha256'),str) or not re.fullmatch(r'[0-9a-f]{64}',suite['source_sha256']):
            raise ValueError('Require a declared source fingerprint.')
        for key in PLATFORM:
            if key in suite and (not isinstance(suite[key],str) or not suite[key].strip()):
                raise ValueError('Invalid platform metadata.')
        inventories.append(indexed)
    left_settings,right_settings = settings(reference),settings(repeat)
    field_status = {key:relation(left_settings,right_settings,key) for key in SETTINGS}
    left_files,right_files = artifacts(reference),artifacts(repeat)
    artifact_status = {name:relation(left_files or {},right_files or {},name) for name in sorted(ARTIFACTS)}
    platform_status = {key:relation(reference,repeat,key) for key in PLATFORM}
    exact_settings = set(left_settings)==set(SETTINGS) and set(right_settings)==set(SETTINGS)
    settings_match = exact_settings and all(value=='match' for value in field_status.values())
    files_match = left_files is not None and right_files is not None and all(value=='match' for value in artifact_status.values())
    comparisons = []
    for key in sorted(inventories[0]):
        before,after = (inventory[key] for inventory in inventories)
        if any('model' in run and (not isinstance(run['model'],str) or not run['model'].strip()) for run in (before,after)):
            raise ValueError('Invalid request model alias.')
        b,a = ({row['id']:row for row in run['cases']} for run in (before,after))
        languages = {}
        for language in ('en','ar'):
            ids = sorted(case_id for case_id,row in b.items() if row['language']==language)
            both_complete = lambda case_id:b[case_id]['outcome']=='completed' and a[case_id]['outcome']=='completed'
            languages[language] = {'cases':len(ids),
                'completed_reference':sum(b[i]['outcome']=='completed' for i in ids),
                'completed_repeat':sum(a[i]['outcome']=='completed' for i in ids),
                'both_completed':sum(both_complete(i) for i in ids),
                'text_equal_when_both_completed':sum(both_complete(i) and b[i]['synthetic_observed_output']==a[i]['synthetic_observed_output'] for i in ids),
                'outcomes_equal':sum(b[i]['outcome']==a[i]['outcome'] for i in ids),
                'exact_flags_equal':sum(b[i]['exact_match']==a[i]['exact_match'] for i in ids),
                'strict_matches_reference':sum(b[i]['exact_match'] for i in ids),
                'strict_matches_repeat':sum(a[i]['exact_match'] for i in ids),
                'nonreproduced_case_ids':[i for i in ids if not both_complete(i) or any(b[i][field]!=a[i][field] for field in ('outcome','exact_match','synthetic_observed_output'))]}
        binding = all('max_output_tokens' in values and type(values['max_output_tokens']) is int
                      and values['max_output_tokens']==run['max_output_tokens']
                      for values,run in ((left_settings,before),(right_settings,after)))
        comparisons.append({'dataset':key[0],'variant':key[1],'dataset_sha256':before['dataset_sha256'],
            'prompt_rules_sha256':before['prompt_rules_sha256'],
            'request_model_alias':relation(before,after,'model'),'output_budget_bound_to_settings':binding,'by_language':languages})
    counts = [row for comparison in comparisons for row in comparison['by_language'].values()]
    total = sum(row['cases'] for row in counts)
    reproduced = all(row['both_completed']==row['cases'] and not row['nonreproduced_case_ids'] for row in counts)
    metadata_match = settings_match and files_match and all(value=='match' for value in platform_status.values()) and all(
        row['request_model_alias']=='match' and row['output_budget_bound_to_settings'] for row in comparisons)
    return {'schema_version':1,'mode':'offline-recorded-exposed-repeat-comparison',
        'declared_sources':{name:{'git_revision':suite['git_revision'],'source_sha256':suite['source_sha256']}
                            for name,suite in (('reference',reference),('repeat',repeat))},
        'source_relation':{'same_git_revision':reference['git_revision']==repeat['git_revision'],
                           'same_declared_source_fingerprint':reference['source_sha256']==repeat['source_sha256']},
        'recorded_dimensions_match':metadata_match,'observed_outputs_reproduced':reproduced,
        'status':'recorded-dimensions-and-outputs-match' if metadata_match and reproduced else 'recorded-comparison-differs-or-is-incomplete',
        'settings':{'field_status':field_status,'exact_known_key_inventories':exact_settings,
                    'payload_sha256':{name:sha256(canonical(values).encode()).hexdigest() for name,values in (('reference',left_settings),('repeat',right_settings))}},
        'model_artifacts':{'known_files':len(ARTIFACTS),'field_status':artifact_status},'platform':platform_status,
        'comparisons':comparisons,'retained_scored_request_positions':total,
        'completed_reference':sum(row['completed_reference'] for row in counts),'completed_repeat':sum(row['completed_repeat'] for row in counts),
        'text_equal_completed_positions':sum(row['text_equal_when_both_completed'] for row in counts),
        'new_model_requests':0,'release_authorization':'Not provided by this diagnostic.',
        'limits':['Compares recorded metadata and retained strings, not actual historical weights/runtime execution or independent authenticity.',
                  'Different Git/source fingerprints remain explicit; matching recorded dimensions is not proof of identical code paths.',
                  'Original Python/torch/transformers versions, complete before/after runtime capture and hardware exclusivity are not established by these two reports.',
                  'Matching request model aliases do not authenticate the worker model; model-file values are declared fingerprints.',
                  'Repeated exposed outputs add no independent quality samples, semantic adjudication or held-out acceptance.',
                  'Timing, resource attribution, recovery equivalence and cost/speedup are not compared; no threshold or promotion state changes.']}


def analyse(root=ROOT):
    raw = [(Path(root)/'evidence'/name).read_bytes() for name in INPUTS]
    result = compare_suites(*(strict_loads(value) for value in raw))
    result['input_report_sha256'] = {name:sha256(value).hexdigest() for name,value in zip(INPUTS,raw)}
    return result


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    try:
        result = analyse()
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        print('Invalid recorded repeat evidence: inputs could not be verified.',file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0  # Diagnostic completion, including mismatch/incompleteness, never promotes a model.


if __name__ == '__main__':
    raise SystemExit(main())
