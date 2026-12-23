"""Synthetic development structure/shortcuts; no model or frozen held-out examples."""

from contextlib import redirect_stderr,redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

from rehearsal import development_coverage as coverage,evaluate


class DevelopmentCoverageTests(unittest.TestCase):
    def document(self):return json.loads((coverage.ROOT/coverage.PACK).read_bytes())

    def test_balanced_structure_is_distinct_from_independent_label_approval(self):
        report=coverage.analyse()
        self.assertEqual((report['annotated_pairs'],report['case_ids'],report['model_requests']),(18,36,0))
        for language in ('en','ar'):
            row=report['by_language'][language]
            self.assertEqual(row['cohorts'],{'extraction':6,'citation':6,'required_abstention':3,'answerable_abstention_control':3})
            self.assertEqual(row['annotated_citation_positions'],{'first':2,'middle':2,'last':2})
        self.assertIn('no owner or independent review',report['label_review'])
        self.assertEqual(report['baseline_candidate_model_results'],'not run')

    def test_shortcuts_cannot_hide_answerable_controls_or_balanced_positions(self):
        report=coverage.analyse()
        for language in ('en','ar'):
            always=report['shortcut_diagnostics']['always_unknown']['by_language'][language]
            self.assertEqual(always['required_abstention'],{'cases':3,'strict_matches':3})
            self.assertEqual(always['answerable_abstention_control'],{'cases':3,'strict_matches':0})
            for strategy in ('first_bracketed_source','last_bracketed_source'):
                self.assertEqual(report['shortcut_diagnostics'][strategy]['by_language'][language]['citation'],{'cases':6,'strict_matches':2})

    def test_pack_is_not_in_execution_selectors_and_keeps_review_notes_outside_prompts(self):
        path=(coverage.ROOT/coverage.PACK).resolve()
        self.assertNotIn(path,{path.resolve() for path in evaluate.DATASETS.values()})
        doc=self.document()
        for note in doc['pair_notes']:
            self.assertTrue(note['author_rationale'])
            self.assertTrue(all(note['author_rationale'] not in case['prompt'] for case in doc['cases']))
        _,_,cases=evaluate.load_dataset(path)
        self.assertEqual(len(cases),36)
        self.assertTrue(any('٧٢' in row['prompt'] and row['expected']=='72' for row in cases))

    def test_identity_notes_target_and_capture_corruption_are_refused(self):
        for change in ('identity','stage','evidence_class','review','notes','target','capture'):
            doc=deepcopy(self.document())
            if change=='identity':doc['dataset']='synthetic-procurement-bilingual-heldout-v2'
            elif change=='stage':doc['provenance']['stage']='acceptance'
            elif change=='evidence_class':doc['provenance']['evidence_class']='real-model accepted'
            elif change=='review':doc['provenance']['label_review']='approved'
            elif change=='notes':doc['pair_notes'][0]=doc['pair_notes'][1]
            elif change=='target':
                for case in doc['cases']:
                    if case['id'].startswith('devstress-cite-first-a-'):case['expected']='S999'
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory);path=root/coverage.PACK;path.parent.mkdir(parents=True);path.write_text(json.dumps(doc),encoding='utf-8')
                with self.subTest(change=change):
                    if change=='capture':
                        loader=coverage.load_dataset
                        with patch.object(coverage,'load_dataset',side_effect=lambda p:(loader(p)[0],'0'*64,loader(p)[2])),self.assertRaises(ValueError):coverage.analyse(root)
                    else:
                        with self.assertRaises(ValueError):coverage.analyse(root)

    def test_predictors_receive_only_raw_prompts_and_never_call_a_model(self):
        reader=Path.read_bytes
        def read(path):
            self.assertEqual(path.name,'bilingual-stress-v1.json')
            return reader(path)
        with patch.object(Path,'read_bytes',autospec=True,side_effect=read),\
                patch.object(coverage,'predict',wraps=coverage.predict) as predictor,\
                patch.object(evaluate,'sample',side_effect=AssertionError('No model')) as sample,\
                patch.object(httpx,'AsyncClient',side_effect=AssertionError('No client')) as client:
            report=coverage.analyse()
        self.assertEqual((len(predictor.call_args_list),report['deterministic_predictions']),(180,180))
        self.assertTrue(all(len(call.args)==2 and all(isinstance(x,str) for x in call.args) and not call.kwargs for call in predictor.call_args_list))
        sample.assert_not_called();client.assert_not_called()

    def test_cli_is_descriptive_and_invalid_errors_omit_private_paths(self):
        out=StringIO()
        with redirect_stdout(out):self.assertEqual(coverage.main([]),0)
        self.assertEqual(json.loads(out.getvalue()),coverage.analyse())
        self.assertIn('Not provided',json.loads(out.getvalue())['release_authorization'])
        out,err=StringIO(),StringIO()
        with patch.object(coverage,'analyse',side_effect=ValueError('PRIVATE-path/token')),redirect_stdout(out),redirect_stderr(err):
            self.assertEqual(coverage.main([]),2)
        self.assertEqual(out.getvalue(),'')
        self.assertNotIn('PRIVATE',err.getvalue())


if __name__=='__main__':unittest.main()
