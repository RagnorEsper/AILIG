from __future__ import annotations

import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from ailig.result_value_0_3 import (
    build_result_error_0_3,
    build_result_ok_0_3,
    match_result_0_3,
    validate_result_value_0_3,
)
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
VECTORS = json.loads((ROOT / "conformance" / "result_values_0_3.json").read_text(encoding="utf-8"))


class ResultValue03Tests(unittest.TestCase):
    def test_public_conformance_schema_is_well_formed(self) -> None:
        schema = json.loads((ROOT / "schemas" / "result-value-conformance-0.3.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(VECTORS)

    def test_all_shared_positive_vectors_validate_and_match(self) -> None:
        for case in VECTORS["valid"]:
            with self.subTest(case=case["id"]):
                self.assertEqual(case["value"], validate_result_value_0_3(case["value"], VECTORS["type"]))
                self.assertEqual((case["value"]["case"], case["value"]["value"]), match_result_0_3(case["value"], VECTORS["type"]))

    def test_all_shared_negative_vectors_fail_closed(self) -> None:
        for case in VECTORS["invalid"]:
            with self.subTest(case=case["id"]):
                with self.assertRaises(ValidationError):
                    validate_result_value_0_3(case["value"], VECTORS["type"])

    def test_constructors_validate_the_selected_payload_only(self) -> None:
        self.assertEqual({"case": "ok", "value": 42}, build_result_ok_0_3(42, VECTORS["type"]))
        self.assertEqual({"case": "error", "value": "falha"}, build_result_error_0_3("falha", VECTORS["type"]))
        with self.assertRaises(ValidationError):
            build_result_ok_0_3(-1, VECTORS["type"])

    def test_nested_result_is_validated_recursively(self) -> None:
        nested = {"kind": "result", "ok": VECTORS["type"], "error": {"kind": "primitive", "name": "bool"}}
        value = {"case": "ok", "value": {"case": "error", "value": "falha"}}
        self.assertEqual(value, validate_result_value_0_3(value, nested))


if __name__ == "__main__":
    unittest.main()
