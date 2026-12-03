from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from ailig.char_semantics_0_3 import (
    char_from_u32_0_3,
    char_to_u32_0_3,
    compare_char_0_3,
    is_unicode_scalar_0_3,
    load_and_validate_char_vectors_0_3,
    validate_char_value_0_3,
)
from ailig.validator import ValidationError


ROOT = Path(__file__).parents[1]
VECTORS_PATH = ROOT / "conformance" / "char_semantics_0_3.json"
SCHEMA_PATH = ROOT / "schemas" / "char-conformance-0.3.schema.json"


class CharSemantics03Tests(unittest.TestCase):
    def vectors(self) -> dict:
        return load_and_validate_char_vectors_0_3()

    def test_shared_vectors_and_schema_are_valid(self) -> None:
        vectors = self.vectors()
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(vectors)
        for vector in vectors["valid"]:
            value = vector["value"]
            code_point = vector["code_point"]
            self.assertEqual(value, validate_char_value_0_3(value))
            self.assertEqual(code_point, char_to_u32_0_3(value))
            self.assertEqual({"case": "some", "value": value}, char_from_u32_0_3(code_point))
            self.assertTrue(is_unicode_scalar_0_3(code_point))
        for code_point in vectors["invalid_code_points"]:
            self.assertEqual({"case": "none"}, char_from_u32_0_3(code_point))
            self.assertFalse(is_unicode_scalar_0_3(code_point))

    def test_vectors_are_hash_bound(self) -> None:
        vectors = self.vectors()
        tampered = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        tampered["valid"][1]["code_point"] = 66
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "char-vectors.json"
            path.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaisesRegex(ValidationError, "canonical hash mismatch"):
                load_and_validate_char_vectors_0_3(path)

    def test_comparisons_are_scalar_number_order(self) -> None:
        for vector in self.vectors()["comparisons"]:
            for suffix in ("eq", "lt", "le", "gt", "ge"):
                self.assertEqual(
                    vector[suffix],
                    compare_char_0_3(
                        f"char.{suffix}",
                        vector["left"],
                        vector["right"],
                    ),
                )

    def test_runtime_rejects_empty_multiple_and_surrogate(self) -> None:
        for value in ("", "ab", "\ud800", "\udfff"):
            with self.subTest(repr=repr(value)), self.assertRaises(ValidationError):
                validate_char_value_0_3(value)

    def test_from_u32_requires_exact_u32_domain(self) -> None:
        for value in (-1, 2**32, True, "65"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                char_from_u32_0_3(value)


if __name__ == "__main__":
    unittest.main()
