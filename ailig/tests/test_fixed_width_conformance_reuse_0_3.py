from __future__ import annotations

import unittest
import unittest.mock

import ailig.fixed_width_integer_conformance_0_3 as conformance


def _minimal_vectors() -> dict:
    return {
        "vectors_sha256": "0" * 64,
        "valid": [
            {"id": "case-u8-valid", "type": "u8", "value": 7},
        ],
        "invalid": [
            {"id": "case-u8-invalid", "type": "u8", "value": 256},
        ],
        "aggregates": [],
        "operations": [
            {
                "id": "case-u8-add",
                "type": "u8",
                "op": "add.checked",
                "left": 7,
                "right": 2,
                "output": "u8",
                "expected_status": "succeeded",
                "expected": 9,
                "expected_failure": None,
            },
        ],
    }


class FixedWidthConformanceReuseTests(unittest.TestCase):
    def test_evaluator_reuses_one_canonical_structured_transaction(self) -> None:
        calls = 0
        original = conformance.run_g_structured_transaction_0_3

        def guarded(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls > 1:
                self.fail("fixed-width conformance recompiles the same structured source per case")
            return original(*args, **kwargs)

        conformance.run_g_structured_transaction_0_3 = guarded
        try:
            with unittest.mock.patch.object(
                conformance,
                "load_and_validate_fixed_width_integer_vectors_0_3",
                return_value=_minimal_vectors(),
            ):
                result = conformance.evaluate_fixed_width_integer_conformance_0_3()
        finally:
            conformance.run_g_structured_transaction_0_3 = original

        self.assertEqual(1, calls)
        self.assertEqual("blocked", result["decision"])
        self.assertEqual(["rust-binary-unavailable"], result["blockers"])
        self.assertTrue(all(item["passed"] for item in result["results"]))


if __name__ == "__main__":
    unittest.main()
