from __future__ import annotations

import unittest

from ailig.structured_linked_outcome_0_3 import _classify


INTEGER_TYPES = ("u8", "u16", "u32", "u64", "u128", "i8", "i16", "i32", "i64", "i128")


class FixedWidthDivisionFailureClassificationTests(unittest.TestCase):
    def test_division_by_zero_preserves_declared_integer_type(self) -> None:
        for name in INTEGER_TYPES:
            with self.subTest(name=name):
                self.assertEqual(
                    {
                        "phase": "execution",
                        "code": "division_by_zero",
                        "detail": f"checked {name} division has zero divisor",
                    },
                    _classify(f"$.arguments: {name} division by zero"),
                )


if __name__ == "__main__":
    unittest.main()
