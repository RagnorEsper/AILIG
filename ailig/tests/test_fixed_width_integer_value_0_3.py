from __future__ import annotations

import json
import unittest
from pathlib import Path

from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
from ailig.structured_linked_executor_0_3 import semantic_runtime_width_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "conformance" / "fixed_width_integers_0_3.json"


class FixedWidthIntegerValue03Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vectors = json.loads(
            VECTORS_PATH.read_text(encoding="utf-8"),
            parse_int=int,
        )

    @staticmethod
    def type_node(name: str) -> dict[str, str]:
        return {"kind": "primitive", "name": name}

    def test_every_declared_width_has_boundary_evidence(self) -> None:
        observed = {item["type"] for item in self.vectors["valid"]}
        self.assertEqual(set(self.vectors["types"]), observed)

    def test_valid_boundaries_are_exact(self) -> None:
        for vector in self.vectors["valid"]:
            with self.subTest(vector=vector["id"]):
                value = int(vector["value"]) if isinstance(vector["value"], str) else vector["value"]
                self.assertEqual(
                    value,
                    validate_typed_runtime_value_0_3(
                        value, self.type_node(vector["type"])
                    ),
                )

    def test_nested_narrow_and_128_bit_aggregates_are_recursive(self) -> None:
        for vector in self.vectors["aggregates"]:
            with self.subTest(vector=vector["id"]):
                if vector["valid"]:
                    self.assertEqual(vector["value"],validate_typed_runtime_value_0_3(vector["value"],vector["type"]))
                else:
                    with self.assertRaises(ValidationError):
                        validate_typed_runtime_value_0_3(vector["value"],vector["type"])

    def test_nested_semantic_width_is_hash_bound(self) -> None:
        for vector in self.vectors["aggregates"]:
            with self.subTest(vector=vector["id"]):
                self.assertEqual(
                    vector["expected_width"],
                    semantic_runtime_width_0_3(vector["type"]),
                )

    def test_out_of_range_and_boolean_values_fail_closed(self) -> None:
        for vector in self.vectors["invalid"]:
            with self.subTest(vector=vector["id"]):
                value = int(vector["value"]) if isinstance(vector["value"], str) else vector["value"]
                with self.assertRaises(ValidationError):
                    validate_typed_runtime_value_0_3(
                        value, self.type_node(vector["type"])
                    )


if __name__ == "__main__":
    unittest.main()
