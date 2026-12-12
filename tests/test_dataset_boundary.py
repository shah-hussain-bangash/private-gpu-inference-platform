"""Dataset decoding failures must stop scoring before model requests; synthetic fixtures only."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rehearsal import evaluate as evaluation


class DatasetBoundaryTests(unittest.IsolatedAsyncioTestCase):
    def document(self):
        return json.loads(evaluation.DATASET.read_bytes())

    def load(self, raw):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'synthetic.json'
            path.write_bytes(raw.encode('utf-8'))
            return evaluation.load_dataset(path)

    def test_duplicate_decoded_keys_are_rejected_at_every_depth(self):
        raw = json.dumps(self.document())
        variants = [
            '{"dataset":"PRIVATE-first",'+raw[1:],
            raw.replace('"expected": "12"','"expected":"PRIVATE-first","expected":"12"',1),
            '{"extra":{"x":1,"\\u0078":2},'+raw[1:],
        ]
        for invalid in variants:
            with self.subTest(kind=variants.index(invalid)), self.assertRaises(ValueError):
                self.load(invalid)

    def test_nonfinite_metadata_cannot_hide_in_ignored_fields(self):
        raw = json.dumps(self.document())
        for value in ('NaN','Infinity','-Infinity','1e999','-1e999'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.load('{"extra":[{"value":'+value+'}],'+raw[1:])

    def test_invalid_dataset_shapes_raise_fixed_value_error(self):
        valid = self.document()
        mutations = [None,[],{},dict(valid,dataset=12),dict(valid,dataset='  '),dict(valid,cases={}),dict(valid,cases=[None])]
        for key in ('id','language','category','prompt','expected'):
            missing=deepcopy(valid);del missing['cases'][0][key];mutations.append(missing)
            wrong=deepcopy(valid);wrong['cases'][0][key]=[];mutations.append(wrong)
        for document in mutations:
            with self.subTest(shape=repr(document)[:60]):
                try:
                    self.load(json.dumps(document))
                except ValueError as error:
                    self.assertEqual(str(error),'Invalid evaluation dataset.')
                else:
                    self.fail('Invalid dataset accepted')

    def test_valid_bytes_and_answer_strings_are_not_normalised(self):
        doc=self.document();doc['extra']={'finite':1.25,'unicode':'عربي'}
        raw=json.dumps(doc,ensure_ascii=False,indent=1)+'\n'
        name,digest,cases=self.load(raw)
        self.assertEqual(name,doc['dataset'])
        self.assertEqual(digest,sha256(raw.encode('utf-8')).hexdigest())
        self.assertEqual(cases,doc['cases'])
        changed=deepcopy(doc)
        for case in changed['cases'][:2]: case['expected']=' 12 '
        self.assertEqual(self.load(json.dumps(changed))[2][0]['expected'],' 12 ')

    def test_pair_category_and_completeness_checks_remain_enforced(self):
        doc=self.document()
        for mutate in ('missing_ar','wrong_category','wrong_answer','duplicate_id'):
            changed=deepcopy(doc)
            if mutate=='missing_ar': del changed['cases'][1]
            if mutate=='wrong_category': changed['cases'][1]['category']='citation'
            if mutate=='wrong_answer': changed['cases'][1]['expected']='13'
            if mutate=='duplicate_id': changed['cases'].append(dict(changed['cases'][0]))
            with self.subTest(mutate=mutate),self.assertRaises(ValueError): self.load(json.dumps(changed))

    async def test_malformed_json_stops_before_any_request_or_heldout_access(self):
        raw=json.dumps(self.document())
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'synthetic.json'
            path.write_text('{"extra":NaN,'+raw[1:],encoding='utf-8')
            payload=path.read_bytes()
            with patch.object(evaluation,'sample',side_effect=AssertionError('No request')) as sample,\
                    patch.object(Path,'read_bytes',autospec=True,side_effect=lambda target: payload if target==path else self.fail('Unexpected dataset access')):
                with self.assertRaisesRegex(ValueError,'Invalid quality evidence JSON'):
                    await evaluation.evaluate(object(),label='invalid',revision='a'*40,environment='protocol-fixture',dataset_path=path)
            sample.assert_not_called()


if __name__ == '__main__':
    unittest.main()
