"""Reproduce early replacement-fixture joins and fixed rehearsal decisions offline."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

from rehearsal.correlation_audit import canonical, capture_markers, read_file
from rehearsal.evidence_json import strict_loads
from rehearsal.evaluate import DATASETS
from rehearsal.release_gate import assess
from rehearsal.trace_gateway import HEX, PREFIX, filter_records


STAGES = ('stable','candidate','rollback')


def audit(directory):
    directory = Path(directory)
    digests, stages, all_ids, revisions, serving_uids = {}, {}, [], set(), []

    def read(relative):
        content = read_file(directory/relative)
        digests[relative] = hashlib.sha256(content).hexdigest()
        return content

    for stage in STAGES:
        evidence = strict_loads(read(f'release-{stage}.json'))
        report = evidence['report']
        revision = report['git_revision']
        revisions.add(revision)
        gate = assess(report, dataset_path=DATASETS['bilingual-holdout-v1'],revision=revision,
            environment='protocol-fixture',max_output_tokens=16,minima={'en':'1','ar':'1'})
        cases = report['cases']
        checks = {
            'stage_labels_match':evidence['stage'] == report['label'] == stage,
            'anonymous_request_denied':type(evidence['unauthenticated_http_status']) is int and evidence['unauthenticated_http_status'] == 401,
            'stored_gate_matches_recomputed':canonical(evidence['gate']) == canonical(gate),
            'expected_decision':gate['decision'] == ('block' if stage == 'candidate' else 'allow'),
            'all_requests_completed':all(case['outcome'] == 'completed' for case in cases),
            'expected_exact_match_failures':sorted(case['id'] for case in cases if not case['exact_match']) ==
                (['holdout-source-01-ar'] if stage == 'candidate' else []),
        }
        folder = f'replacement-{stage}-correlation'
        checks.update(capture_markers(directory, folder, digests))
        identities = {}
        for line in read(folder+'/pods.tsv').decode('utf-8').splitlines():
            name, uid, node = line.split('\t')
            if (not re.fullmatch(r'[a-z0-9-]{1,253}',name)
                or not re.fullmatch(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}',uid)
                or not node or name in identities or uid in identities.values()):
                raise ValueError('Invalid Pod inventory.')
            identities[name] = uid
        if not 0 < len(identities) <= 16:
            raise ValueError('Missing or excessive Pod inventory.')
        trace_files = sorted((directory/folder).glob('trace-*.json'))
        if not 0 < len(trace_files) <= 32:
            raise ValueError('Missing or excessive trace inventory.')
        index, rejected, rows, limited, components_match = defaultdict(list), 0, 0, False, True
        for path in trace_files:
            match = re.fullmatch(r'trace-(.+)-(gateway|vllm)\.json',path.name)
            if match is None or match[1] not in identities:
                raise ValueError('Trace has no retained Pod identity.')
            trace = strict_loads(read(path.relative_to(directory).as_posix()))
            if (type(trace.get('schema_version')) is not int or trace['schema_version'] != 1
                or type(trace['rejected_or_overflow_rows']) is not int or trace['rejected_or_overflow_rows'] < 0):
                raise ValueError('Invalid trace metadata.')
            filtered = filter_records(PREFIX+canonical(row) for row in trace['records'])
            rejected += trace['rejected_or_overflow_rows']+filtered['rejected_or_overflow_rows']
            for row in filtered['records']:
                components_match &= row['component'] in ({'upstream'} if match[2] == 'vllm' else {'gateway','gateway_httpx'})
                index[(row['probe_id'],row['component'],row['event'])].append((row,identities[match[1]]))
                limited |= row['event'] == 'trace.limit_reached'
                rows += 1
        checks['trace_export_complete'] = rejected == 0 and not limited
        checks['trace_components_match_container'] = components_match
        ids, matched, observed_uids = [], 0, set()
        for case in cases:
            diagnostic = case['diagnostic']
            pid, rid = diagnostic['probe_id'], diagnostic.get('request_id')
            if not isinstance(pid,str) or not HEX.fullmatch(pid):
                raise ValueError('Invalid caller probe ID.')
            ids.append(pid)
            gateway = index[(pid,'gateway','request.received')]
            upstream = index[(pid,'upstream','request.received')]
            observed = index[(pid,'gateway','gateway.observation')]
            if (len(gateway) == len(upstream) == len(observed) == 1
                and isinstance(rid,str) and HEX.fullmatch(rid)
                and type(diagnostic.get('status')) is int and diagnostic['status'] == 200
                and observed[0][0].get('request_id') == rid
                and observed[0][0].get('outcome') == case['outcome']
                and gateway[0][1] == upstream[0][1] == observed[0][1]):
                matched += 1
                observed_uids.add(observed[0][1])
        checks['unique_probe_ids'] = len(set(ids)) == len(ids)
        checks['all_requests_join_same_pod_receipts_and_outcomes'] = matched == len(cases)
        checks['one_serving_pod_observed'] = len(observed_uids) == 1
        all_ids.extend(ids)
        serving_uids.extend(observed_uids)
        stages[stage] = dict(passed=all(checks.values()),checks=checks,requests=len(cases),
            joined_requests=matched,recomputed_decision=gate['decision'],by_language=gate['by_language'],
            retained_pods=len(identities),observed_serving_pods=len(observed_uids),trace_rows=rows,rejected_rows=rejected)
    checks = dict(same_tested_revision=len(revisions) == 1,
        unique_probe_ids_across_stages=len(set(all_ids)) == len(all_ids),
        distinct_serving_pod_per_stage=len(serving_uids) == len(STAGES) == len(set(serving_uids)))
    return dict(schema_version=1,scope='Offline synthetic replacement fixture consistency; not quality acceptance or timeout causality.',
        passed=all(checks.values()) and all(stage['passed'] for stage in stages.values()),
        checks=checks,stages=stages,input_sha256=digests)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    args = parser.parse_args(argv)
    try:
        result = audit(args.directory)
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
        print(json.dumps(dict(schema_version=1,passed=False,error='invalid_or_unavailable_replacement_input')))
        return 2
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
