"""Finite, unambiguous JSON examples only; no model/service work."""

import unittest

from rehearsal.evidence_json import strict_loads


class EvidenceJsonTests(unittest.TestCase):
    def test_valid_finite_json_and_literal_constant_strings(self):
        self.assertEqual(strict_loads(b'{"x":[1,0.5,true,null,"NaN","Infinity"],"ar":"\\u0627"}'),
                         {'x':[1,0.5,True,None,'NaN','Infinity'],'ar':'ا'})

    def test_duplicate_keys_at_any_depth_including_unicode_aliases(self):
        for raw in ('{"a":1,"a":2}', '{"x":[{"a":1,"a":1}]}',
                    '{"a":1,"\\u0061":2}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict_loads(raw)

    def test_nonfinite_constants_and_overflow_rejected_at_any_depth(self):
        for token in ('NaN','Infinity','-Infinity','1e999','-1e999'):
            for raw in (token,'{"x":['+token+']}'):
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    strict_loads(raw)

    def test_invalid_inputs_have_fixed_error_without_raw_values(self):
        for raw in ('{"PRIVATE":', '{"PRIVATE":1,"PRIVATE":2}',b'\xffPRIVATE',None):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError,'^Invalid quality evidence JSON\\.$'):
                strict_loads(raw)


if __name__ == '__main__':
    unittest.main()
