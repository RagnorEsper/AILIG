from __future__ import annotations

import unittest

from ailig.interpreter import ExecutionError, execute_module
from ailig.structural_fuzz import generate_structural_cases
from ailig.validator import ValidationError


class StructuralFuzzTests(unittest.TestCase):
    def test_generator_is_reproducible_and_balanced(self) -> None:
        left = generate_structural_cases(seed=0xA11C5A00, count=100)
        right = generate_structural_cases(seed=0xA11C5A00, count=100)
        self.assertEqual(left, right)
        self.assertEqual(80, sum(case.expected_success for case in left))
        self.assertEqual(20, sum(not case.expected_success for case in left))
        categories = {case.category for case in left}
        self.assertTrue({
            "valid-ordered",
            "valid-shuffled",
            "overflow",
            "cycle",
            "missing-source",
            "type-mismatch",
            "invalid-bool",
        }.issubset(categories))

    def test_generated_cases_match_python_expectations(self) -> None:
        cases = generate_structural_cases(seed=0xA11C5A00, count=100)
        seen_operations = set()
        for case in cases:
            seen_operations.update(operation["op"] for operation in case.module["operations"])
            with self.subTest(case=case.name, category=case.category):
                try:
                    execute_module(case.module)
                except (ValidationError, ExecutionError):
                    succeeded = False
                else:
                    succeeded = True
                self.assertEqual(case.expected_success, succeeded)
        self.assertTrue({
            "const.int",
            "const.bool",
            "arith.add",
            "arith.sub",
            "arith.mul",
            "cmp.eq",
            "cmp.lt",
            "value.select",
            "result.return",
        }.issubset(seen_operations))


if __name__ == "__main__":
    unittest.main()
