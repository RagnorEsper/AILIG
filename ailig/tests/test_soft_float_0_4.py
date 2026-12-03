import json
from pathlib import Path
import unittest
from ailig import soft_float_0_4 as fp

class SoftFloatTests(unittest.TestCase):
    def test_shared_expected_rounding_and_special_vectors(self):
        vectors = json.loads((Path(__file__).parents[1]/'conformance/soft_float_candidate_0_4.json').read_text())
        for v in vectors:
            with self.subTest(vector=v):
                self.assertEqual(v['expected'], fp.binary(v['width'],v['op'],v['left'],v['right']))

    def test_signed_zero_nan_comparisons_and_unary(self):
        self.assertTrue(fp.compare(32,'eq','00000000','80000000'))
        for op in ('eq','lt','le','gt','ge'):
            self.assertFalse(fp.compare(32,op,'7fc00000','3f800000'))
        self.assertTrue(fp.compare(32,'ne','7fc00000','7fc00000'))
        self.assertEqual('80000000',fp.unary(32,'neg','00000000'))
        self.assertEqual('7fc00000',fp.normalize_nan(32,'ffffffff'))
        self.assertEqual('subnormal',fp.classify(64,'0000000000000001'))

    def test_invalid_transport_and_operations(self):
        for width,bits in ((True,'00000000'),(16,'0000'),(32,'ABCDEF00'),(32,'0'),(64,'0'*17)):
            with self.subTest(width=width,bits=bits),self.assertRaises(ValueError): fp.validate_bits(width,bits)
        with self.assertRaises(ValueError): fp.binary(32,'sqrt','00000000','00000000')
