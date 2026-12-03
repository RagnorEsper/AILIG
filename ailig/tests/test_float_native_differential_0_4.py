import hashlib
import unittest

from ailig.float_native_differential_0_4 import cases


class NativeFloatCorpusTests(unittest.TestCase):
    def test_default_corpus_has_stable_cross_platform_input_bytes(self):
        corpus = cases()
        content = ''.join(f'{w} {op} {a} {b}\n' for w, op, a, b in corpus).encode('ascii')
        self.assertEqual(11352, len(corpus))
        self.assertEqual('13d002a0c425c1c9ee40854b85782792da01a5e3649c1e60e97188e9a3f21707', hashlib.sha256(content).hexdigest())

    def test_boundaries_are_always_present_and_invalid_budgets_rejected(self):
        corpus = cases(random_per_width=0)
        self.assertEqual(1352, len(corpus))
        self.assertIn((32, 'div', '00000000', '00000000'), corpus)
        self.assertIn((64, 'add', '7ff0000000000000', 'fff0000000000000'), corpus)
        for count in (-1, 10001, True, 1.5):
            with self.assertRaises(ValueError):
                cases(random_per_width=count)
