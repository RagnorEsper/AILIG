import unittest

from ailig import canonical, validator


class CanonicalCompatibilityTests(unittest.TestCase):
    def test_validator_exports_the_identical_error_and_canonical_functions(self):
        self.assertIs(canonical.ValidationError, validator.ValidationError)
        self.assertIs(canonical.canonical_hash, validator.canonical_hash)
        self.assertIs(canonical.canonical_bytes, validator.canonical_bytes)
        self.assertEqual(b'{"a":1,"z":"\xc3\xa7"}', validator.canonical_bytes({'z': 'ç', 'a': 1}))
        with self.assertRaises(validator.ValidationError):
            canonical.canonical_bytes({'native': [1.0]})

    def test_python_adapters_cannot_hide_float_values_or_coerce_object_keys(self):
        for value in [{'native': (1.0,)}, {'native': (float('nan'),)}, {1: 'coerced'}, {False: 'coerced'}]:
            with self.subTest(value=value), self.assertRaises(validator.ValidationError):
                canonical.canonical_bytes(value)
        self.assertEqual(b'[1,2]', canonical.canonical_bytes((1, 2)))
