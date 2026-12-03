import unittest
from ailig.systems_integer_0_4 import evaluate
from ailig.validator import ValidationError


class SystemsIntegerCandidateTests(unittest.TestCase):
    def test_exhaustive_byte_bit_patterns(self):
        for a in range(256):
            for b in range(256):
                for op, expected in (("and", a & b), ("or", a | b), ("xor", a ^ b)):
                    self.assertEqual(expected, evaluate("u8", op, a, b))

    def test_signed_shift_and_remainder(self):
        self.assertEqual(-2, evaluate("i8", "shr", -3, 1))
        self.assertEqual(-128, evaluate("i8", "shl", 64, 1))
        self.assertEqual(-1, evaluate("i8", "rem", -7, 3))
        self.assertEqual(0, evaluate("i8", "rem", -128, -1))
        for bits in (8,16,32,64,128):
            self.assertEqual(0, evaluate(f"u{bits}", "shl", 1 << (bits-1), 1))
            with self.assertRaises(ValidationError): evaluate(f"u{bits}", "shr", 0, bits)

    def test_invalid_inputs_fail_closed(self):
        for args in (("u8","and",True,1),("u8","and",256,1),("u8","shr",0,-1),
                     ("u8","rem",1,0),("u8","unknown",1,1),("u7","and",1,1)):
            with self.subTest(args=args), self.assertRaises(ValidationError): evaluate(*args)
