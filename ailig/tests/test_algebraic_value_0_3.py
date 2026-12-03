from __future__ import annotations

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads(
    (ROOT / "conformance" / "algebraic_values_0_3.json").read_text(encoding="utf-8")
)


class AlgebraicValue03Tests(unittest.TestCase):
    def test_public_vector_schema_is_well_formed(self) -> None:
        schema = json.loads(
            (ROOT / "schemas" / "algebraic-value-conformance-0.3.schema.json").read_text(
                encoding="utf-8"
            )
        )
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(VECTORS)

    def test_shared_positive_vectors_validate_recursively(self) -> None:
        for vector in VECTORS["valid"]:
            with self.subTest(vector=vector["id"]):
                type_node = VECTORS["types"][vector["type"]]
                self.assertEqual(
                    vector["value"],
                    validate_typed_runtime_value_0_3(vector["value"], type_node),
                )

    def test_shared_negative_vectors_fail_closed(self) -> None:
        for vector in VECTORS["invalid"]:
            with self.subTest(vector=vector["id"]):
                type_node = VECTORS["types"][vector["type"]]
                with self.assertRaises(ValidationError):
                    validate_typed_runtime_value_0_3(vector["value"], type_node)

    def test_nested_aggregate_product_sum_and_option_are_composable(self) -> None:
        nested_type = {
            "kind": "tuple",
            "elements": [
                {
                    "kind": "record",
                    "fields": [
                        {"name": "items", "type": VECTORS["types"]["array"]},
                        {"name": "maybe", "type": VECTORS["types"]["option"]},
                    ],
                },
                VECTORS["types"]["variant"],
            ],
        }
        value = [
            {"items": [1, 2, 3], "maybe": {"case": "some", "value": 7}},
            {"case": "ready", "value": 9},
        ]
        self.assertEqual(value, validate_typed_runtime_value_0_3(value, nested_type))


if __name__ == "__main__":
    unittest.main()
