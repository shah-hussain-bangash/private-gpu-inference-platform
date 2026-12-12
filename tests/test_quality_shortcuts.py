"""Exposed/synthetic shortcut checks only; no model or fresh held-out requests."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal.quality_shortcuts import EXPOSED, ROOT, STRATEGIES, analyse, main, predict


class ShortcutTests(unittest.TestCase):
    def test_literal_prompt_only_rules_and_missing_tokens(self):
        prompt = '[S5] Record Q-١٢: 892.50. [S9] Total ٤٧.'
        self.assertEqual([predict(prompt, strategy) for strategy in STRATEGIES],
                         ['UNKNOWN', '5', '47', 'S5', 'S9'])
        for strategy in STRATEGIES[1:]:
            self.assertEqual(predict('No evidence.', strategy), '')
        with self.assertRaises(ValueError):
            predict('PRIVATE', 'unknown_strategy')

    def test_always_unknown_exposes_missing_answerable_controls(self):
        report = analyse()
        self.assertEqual((report['case_ids'], report['english_arabic_pairs'],
                          report['deterministic_predictions'], report['model_requests']), (60,30,300,0))
        for language in ('en','ar'):
            dev = report['datasets'][0]['strategies']['always_unknown']['by_language'][language]
            self.assertEqual(dev['cohorts']['required_abstention']['strict_matches'], 3)
            self.assertEqual(dev['cohorts']['answerable_abstention_control']['cases'], 0)
            holdout = report['datasets'][1]['strategies']['always_unknown']['by_language'][language]
            self.assertEqual(holdout['cohorts']['answerable_abstention_control'],
                             {'cases':2,'strict_matches':0,'unknown_outputs':2,'empty_outputs':0})

    def test_fresh_identity_is_refused_and_cli_error_does_not_export_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'evaluation').mkdir()
            document = json.loads((ROOT/'evaluation'/f'{EXPOSED[0]}.json').read_bytes())
            document['dataset'] = 'synthetic-procurement-bilingual-heldout-v2'
            (root/'evaluation'/f'{EXPOSED[0]}.json').write_text(json.dumps(document), encoding='utf-8')
            with self.assertRaises(ValueError):
                analyse(root)
        output = StringIO()
        with patch('rehearsal.quality_shortcuts.analyse', side_effect=ValueError('PRIVATE')), redirect_stdout(output):
            self.assertEqual(main([]), 2)
        self.assertNotIn('PRIVATE', output.getvalue())

    def test_only_fixed_exposed_paths_are_loaded_and_output_omits_prompt_text(self):
        from rehearsal.evaluate import load_dataset
        with patch('rehearsal.quality_shortcuts.load_dataset', wraps=load_dataset) as loader:
            report = analyse()
        self.assertEqual([call.args[0].name for call in loader.call_args_list],
                         [f'{name}.json' for name in EXPOSED])
        encoded = json.dumps(report)
        prompt = load_dataset(ROOT/'evaluation'/f'{EXPOSED[0]}.json')[2][0]['prompt']
        self.assertNotIn(prompt, encoded)
        self.assertNotIn('expected', report)

    def test_predictions_are_fixed_before_gold_scoring(self):
        from rehearsal.evaluate import load_dataset
        original = analyse()

        def changed(path):
            dataset,digest,cases = load_dataset(path)
            return dataset,digest,[{**case,'expected':'NEVER-A-PREDICTION'} for case in cases]

        with patch('rehearsal.quality_shortcuts.load_dataset', side_effect=changed):
            changed_report = analyse()
        for index,row in enumerate(changed_report['datasets']):
            for strategy in STRATEGIES:
                for language in ('en','ar'):
                    result = row['strategies'][strategy]['by_language'][language]
                    previous = original['datasets'][index]['strategies'][strategy]['by_language'][language]
                    self.assertEqual(result['strict_matches'], 0)
                    self.assertEqual(result['unknown_outputs'], previous['unknown_outputs'])
                    self.assertEqual(result['empty_outputs'], previous['empty_outputs'])

    def test_strict_matching_does_not_turn_digit_normalisation_into_model_credit(self):
        self.assertEqual(predict('العدد ١٢', 'first_digit_run'), '12')
        # This is the declared heuristic, not a change to the release scorer.
        from rehearsal.evaluate import classify_output
        self.assertNotEqual(classify_output('١٢','12'), 'exact')


if __name__ == '__main__':
    unittest.main()
