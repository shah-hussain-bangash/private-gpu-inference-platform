"""Count-based generation evidence checks; never run inference or score held-out answers."""

from collections import Counter
import math

from rehearsal.evaluate import load_dataset


def nonnegative_integer(value):
    return type(value) is int and value >= 0


def observation_errors(row, settings):
    observed = row.get('generation')
    if not isinstance(observed,dict):
        return ['missing_generation']
    errors = []
    if row.get('outcome') != 'completed':
        errors.append('request_incomplete')
    request = observed.get('request_settings')
    if not isinstance(request,dict):
        errors.append('request_settings')
    else:
        integers = {'max_tokens':settings['max_output_tokens'],'context_tokens':settings['context_tokens']}
        if any(type(request.get(key)) is not int or request[key] != value for key,value in integers.items()):
            errors.append('request_settings')
        for key in ('temperature','top_p'):
            value = request.get(key)
            if type(value) not in (int,float) or value != settings[key] or not math.isfinite(value):
                if 'request_settings' not in errors:
                    errors.append('request_settings')
    prompt, usage = observed.get('prompt_tokens'), observed.get('usage')
    if not nonnegative_integer(prompt):
        errors.append('prompt_count')
    elif prompt + settings['max_output_tokens'] > settings['context_tokens']:
        errors.append('context_reservation')
    if not isinstance(usage,dict) or not all(nonnegative_integer(usage.get(key))
            for key in ('prompt_tokens','completion_tokens','total_tokens')):
        errors.append('usage_counts')
    else:
        if usage['total_tokens'] != usage['prompt_tokens'] + usage['completion_tokens']:
            errors.append('usage_sum')
        if usage['prompt_tokens'] != prompt:
            errors.append('prompt_count_mismatch')
        if usage['completion_tokens'] > settings['max_output_tokens']:
            errors.append('output_budget')
        if usage['total_tokens'] > settings['context_tokens']:
            errors.append('observed_context')
    if observed.get('finish_reason') not in ('stop','length'):
        errors.append('finish_reason')
    return errors


def generation_gate(suite, policy, freeze, root):
    required = []
    for name, filename in (('challenge','bilingual-workstation-challenge-v1.json'),('heldout','bilingual-heldout-v2.json')):
        dataset, _, cases = load_dataset(root/'evaluation'/filename)
        for variant in (policy['comparison_baseline'],freeze['candidate']):
            required.append((dataset,variant,cases))
    runs = suite.get('runs',[])
    if not isinstance(runs,list):
        return {'passed':False,'status':'invalid-run-inventory'}
    profiles, missing, duplicate, ignored = [], 0, 0, 0
    required_keys = {(dataset,variant) for dataset,variant,_ in required}
    for run in runs:
        if (not isinstance(run,dict) or not isinstance(run.get('dataset'),str)
            or not isinstance(run.get('prompt_variant'),str)
            or (run['dataset'],run['prompt_variant']) not in required_keys):
            ignored += 1
    for dataset,variant,cases in required:
        matches = [run for run in runs if isinstance(run,dict)
                   and run.get('dataset') == dataset and run.get('prompt_variant') == variant]
        missing += not matches
        duplicate += len(matches) > 1
        rows = matches[0].get('cases',[]) if len(matches) == 1 else []
        if not isinstance(rows,list):
            rows = []
        expected = {case['id']:case['language'] for case in cases}
        inventory = (len(rows) == len(cases) and all(isinstance(row,dict) and isinstance(row.get('id'),str) for row in rows)
                     and len({row['id'] for row in rows}) == len(rows)
                     and all(row['id'] in expected and row.get('language') == expected[row['id']] for row in rows))
        languages = {}
        for language in ('en','ar'):
            selected = [row for row in rows if isinstance(row,dict) and isinstance(row.get('id'),str)
                        and expected.get(row['id']) == language and row.get('language') == language]
            invalid, valid = Counter(), []
            for row in selected:
                errors = observation_errors(row,policy['settings'])
                if errors:
                    invalid.update(errors)
                else:
                    valid.append(row['generation'])
            languages[language] = {'expected_cases':sum(case['language'] == language for case in cases),
                'cases_seen':len(selected),'valid_observations':len(valid),
                'invalid_observations':len(selected)-len(valid),'invalid_reasons':dict(invalid),
                'valid_finish_reasons':{reason:sum(row['finish_reason'] == reason for row in valid) for reason in ('stop','length')},
                'maximum_prompt_tokens':max((row['prompt_tokens'] for row in valid),default=None),
                'maximum_completion_tokens':max((row['usage']['completion_tokens'] for row in valid),default=None)}
        passed = inventory and all(row['valid_observations'] == row['expected_cases'] for row in languages.values())
        profiles.append({'dataset':dataset,'prompt_variant':variant,'case_inventory_valid':inventory,
                         'passed':passed,'by_language':languages})
    return {'passed':not missing and not duplicate and all(row['passed'] for row in profiles),
            'status':'observed-metadata-consistency-only','required_runs':len(required),
            'missing_required_runs':missing,'duplicate_required_runs':duplicate,'ignored_other_runs':ignored,
            'length_finish_policy':'Reported separately; no additional stop-only quality threshold.',
            'profiles':profiles}
