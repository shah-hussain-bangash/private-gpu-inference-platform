"""Exposed/template-routing diagnostics only; no model or pending held-out input."""

from contextlib import redirect_stderr,redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal import quality_routing as routing
from rehearsal.evaluate import load_dataset


class RoutingTests(unittest.TestCase):
    def test_cue_detector_only_receives_raw_text_and_declares_its_priority(self):
        self.assertEqual(routing.cue_route('Return the source ID or UNKNOWN.'),'citation')
        self.assertEqual(routing.cue_route('أعد رمز مصدر القرار.'),'citation')
        self.assertEqual(routing.cue_route('لا يوجد دليل. أجب UNKNOWN.'),'abstention')
        self.assertEqual(routing.cue_route('Return the count.'),'extraction')

    def test_exposed_cues_and_selected_stress_failures_remain_separate(self):
        report = routing.analyse()
        self.assertEqual((report['case_ids'],report['english_arabic_pairs'],report['model_requests']),(60,30,0))
        for language in ('en','ar'):
            exposed = report['exposed_total']['by_language'][language]
            stress = report['stress_fixtures']['by_language'][language]
            self.assertEqual((exposed['cases'],exposed['category_matches']),(30,30))
            self.assertEqual((stress['cases'],stress['category_matches']),(8,3))
            self.assertEqual(stress['selected_prefix_matches_oracle'],{'task-routed':5,'bilingual-fewshot-v1':3})
            self.assertEqual(len(stress['category_mismatch_case_ids']),5)

    def test_category_errors_are_not_automatically_instruction_changes(self):
        structure = routing.analyse()['prefix_structure']
        baseline,candidate = structure['task-routed'],structure['bilingual-fewshot-v1']
        self.assertEqual((baseline['distinct_prefixes'],candidate['distinct_prefixes']),(2,3))
        self.assertEqual((baseline['alternate_category_choices'],baseline['alternate_choices_changing_prefix'],baseline['alternate_choices_sharing_prefix']),(120,80,40))
        self.assertEqual((candidate['alternate_choices_changing_prefix'],candidate['alternate_choices_sharing_prefix']),(120,0))

    def test_only_fixed_exposed_corpora_are_loaded_without_any_request(self):
        import httpx
        from rehearsal import evaluate
        with patch.object(routing,'load_dataset',wraps=load_dataset) as loader,\
                patch.object(evaluate,'sample',side_effect=AssertionError('No model calls')) as sample,\
                patch.object(httpx,'AsyncClient',side_effect=AssertionError('No network clients')) as client,\
                patch.object(routing,'cue_route',wraps=routing.cue_route) as predictor:
            report = routing.analyse()
        self.assertEqual([call.args[0].name for call in loader.call_args_list],[name+'.json' for name in routing.EXPOSED])
        self.assertEqual(len(predictor.call_args_list),76)
        self.assertTrue(all(len(call.args)==1 and isinstance(call.args[0],str) and not call.kwargs for call in predictor.call_args_list))
        sample.assert_not_called()
        client.assert_not_called()
        raw_prompt = load_dataset(routing.ROOT/'evaluation/bilingual-v1.json')[2][0]['prompt']
        self.assertNotIn(raw_prompt,json.dumps(report))

    def test_answer_labels_never_change_diagnostic_and_categories_only_score_predictions(self):
        original = routing.analyse()
        def changed_answers(path):
            dataset,digest,cases = load_dataset(path)
            return dataset,digest,[dict(case,expected='NOT-AN-INPUT') for case in cases]
        with patch.object(routing,'load_dataset',side_effect=changed_answers):
            self.assertEqual(routing.analyse(),original)
        def changed_categories(path):
            dataset,digest,cases = load_dataset(path)
            rotated = {'extraction':'citation','citation':'abstention','abstention':'extraction'}
            return dataset,digest,[dict(case,category=rotated[case['category']]) for case in cases]
        with patch.object(routing,'load_dataset',side_effect=changed_categories):
            changed = routing.analyse()
        for language in ('en','ar'):
            before = original['exposed_total']['by_language'][language]
            after = changed['exposed_total']['by_language'][language]
            self.assertEqual(before['predicted_categories'],after['predicted_categories'])
            self.assertEqual(after['category_matches'],0)

    def test_nonexposed_identity_or_duplicate_ids_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'evaluation').mkdir()
            document = json.loads((routing.ROOT/'evaluation/bilingual-v1.json').read_bytes())
            document['dataset'] = 'synthetic-procurement-bilingual-heldout-v2'
            (root/'evaluation/bilingual-v1.json').write_text(json.dumps(document),encoding='utf-8')
            with self.assertRaises(ValueError): routing.analyse(root)
        first = load_dataset(routing.ROOT/'evaluation/bilingual-v1.json')[2]
        def duplicate(path):
            dataset,digest,_ = load_dataset(path)
            return dataset,digest,first
        with patch.object(routing,'load_dataset',side_effect=duplicate),self.assertRaises(ValueError):
            routing.analyse()

    def test_selector_ast_is_not_executed_or_assumed_after_a_shape_change(self):
        source = "raise RuntimeError('MUST NOT EXECUTE')\nasync def evaluate():\n prompt = prefixes[case['category']] + case['prompt']\n"
        self.assertEqual(routing.selector_layout(source)['status'],'recognised')
        self.assertEqual(routing.selector_layout(source.replace("case['category']","route_request(case['prompt'])")),{'status':'unrecognised'})

    def test_cli_retains_known_failures_without_authority_and_sanitises_invalid_input(self):
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(routing.main([]),0)
        self.assertEqual(json.loads(output.getvalue()),routing.analyse())
        self.assertIn('Not provided',json.loads(output.getvalue())['release_authorization'])
        output,errors = StringIO(),StringIO()
        with patch.object(routing,'analyse',side_effect=ValueError('/PRIVATE/token')),redirect_stdout(output),redirect_stderr(errors):
            self.assertEqual(routing.main([]),2)
        self.assertEqual(output.getvalue(),'')
        self.assertNotIn('PRIVATE',errors.getvalue())


if __name__ == '__main__':
    unittest.main()
