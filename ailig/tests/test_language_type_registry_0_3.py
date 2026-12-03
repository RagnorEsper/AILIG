from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from ailig.language_type_registry_0_3 import (
    REGISTRY_PATH,
    load_language_type_registry_0_3,
    validate_language_type_registry_0_3,
)
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.validator import ValidationError


ROOT = Path(__file__).parents[1]
SCHEMA_PATH = ROOT / "schemas" / "language-type-registry-0.3.schema.json"


class LanguageTypeRegistry03Tests(unittest.TestCase):
    def registry(self) -> dict:
        return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    def test_live_registry_is_semantically_and_structurally_valid(self) -> None:
        registry = self.registry()
        self.assertEqual(registry, load_language_type_registry_0_3())
        self.assertIs(registry, validate_language_type_registry_0_3(registry))
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(registry)

    def test_registry_explicitly_supersedes_0_2_without_mutating_it(self) -> None:
        current = self.registry()
        legacy = json.loads(
            (ROOT / "spec" / "LANGUAGE_TYPE_REGISTRY_0_2.json").read_text(encoding="utf-8")
        )
        self.assertEqual("ailig.language-type-registry/0.2", current["supersedes"])
        self.assertEqual("ailig.language-type-registry/0.2", legacy["schema"])
        legacy_ids = {item["id"] for item in legacy["constructors"]}
        current_ids = {item["id"] for item in current["constructors"]}
        self.assertFalse({"bytes", "string"} & legacy_ids)
        self.assertTrue({"bytes", "string"} <= current_ids)

    def test_bounded_constructor_contract_matches_descriptors_and_operations(self) -> None:
        registry = self.registry()
        constructors = {item["id"]: item for item in registry["constructors"]}
        self.assertEqual(["max_bytes:u64"], constructors["bytes"]["parameters"])
        self.assertEqual(
            ["max_utf8_bytes:u64", "normalization:none"],
            constructors["string"]["parameters"],
        )
        self.assertEqual("declared-capacity", constructors["bytes"]["resource_bound"])
        self.assertEqual("declared-capacity", constructors["string"]["resource_bound"])
        maximum = registry["limits"]["maximum_bounded_bytes"]
        build_language_type_descriptor_0_3(
            "pure", {"kind": "bytes", "max_bytes": maximum}
        )
        build_language_type_descriptor_0_3(
            "pure",
            {
                "kind": "string",
                "max_utf8_bytes": registry["limits"]["maximum_bounded_string_utf8_bytes"],
                "normalization": "none",
            },
        )
        operations = json.loads(
            (ROOT / "spec" / "OPERATION_REGISTRY_0_3.json").read_text(encoding="utf-8")
        )["operations"]
        bounded_signatures = " ".join(
            item["signature"]
            for name, item in operations.items()
            if name.startswith(("bytes.", "string.", "const.bytes", "const.string"))
        )
        self.assertIn("bytes<", bounded_signatures)
        self.assertIn("string<", bounded_signatures)

    def test_freeze_candidate_is_an_exhaustive_disjoint_partition(self) -> None:
        registry = self.registry()
        candidate = registry["freeze_candidate"]
        for key, declared_key in (
            ("primitive_types", "primitive_types"),
            ("constructors", "constructors"),
        ):
            executable = set(candidate["executable"][key])
            not_frozen = set(candidate["not_frozen"][key])
            declared = {item["id"] for item in registry[declared_key]}
            self.assertFalse(executable & not_frozen)
            self.assertEqual(declared, executable | not_frozen)
        self.assertEqual("ready", candidate["status"])

    def test_noncanonical_registry_variants_are_rejected(self) -> None:
        mutations = []

        unknown = copy.deepcopy(self.registry())
        unknown["ambient_conversion"] = True
        mutations.append(unknown)

        missing_bound = copy.deepcopy(self.registry())
        next(item for item in missing_bound["constructors"] if item["id"] == "bytes").pop(
            "resource_bound"
        )
        mutations.append(missing_bound)

        invalid_parameter = copy.deepcopy(self.registry())
        next(item for item in invalid_parameter["constructors"] if item["id"] == "string")[
            "parameters"
        ] = ["max_utf8_bytes:u32", "normalization:NFC"]
        mutations.append(invalid_parameter)

        invalid_limit = copy.deepcopy(self.registry())
        invalid_limit["limits"]["maximum_bounded_bytes"] = 1_048_577
        mutations.append(invalid_limit)

        incomplete_freeze = copy.deepcopy(self.registry())
        incomplete_freeze["freeze_candidate"]["not_frozen"]["constructors"].remove("result")
        mutations.append(incomplete_freeze)

        for index, mutation in enumerate(mutations):
            with self.subTest(index=index), self.assertRaises(ValidationError):
                validate_language_type_registry_0_3(mutation)


if __name__ == "__main__":
    unittest.main()
