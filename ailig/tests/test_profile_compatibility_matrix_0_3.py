from __future__ import annotations
from ailig.systems_integer_0_4 import OPERATIONS as SYSTEMS_INTEGER_OPERATIONS

from ailig.float_bounded_0_4 import OPERATIONS as FLOAT_OPERATIONS

import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from ailig.profile_compatibility_matrix_0_3 import (
    CORE_CONSTRUCTORS,
    CORE_PRIMITIVES,
    MATRIX_PATH,
    build_profile_compatibility_matrix_0_3,
    load_profile_compatibility_matrix_0_3,
    validate_profile_compatibility_matrix_0_3,
)
from ailig.recursive_graph_0_4 import OPERATIONS as GRAPH_OPERATIONS
from ailig.validator import ValidationError


ROOT = Path(__file__).parents[1]
SCHEMA_PATH = ROOT / "schemas" / "profile-compatibility-matrix-0.3.schema.json"


class ProfileCompatibilityMatrix03Tests(unittest.TestCase):
    def matrix(self) -> dict:
        return json.loads(MATRIX_PATH.read_text(encoding="utf-8"))

    def test_live_matrix_is_regenerated_from_authorities_and_schema_valid(self) -> None:
        matrix = self.matrix()
        self.assertEqual(matrix, build_profile_compatibility_matrix_0_3())
        self.assertEqual(matrix, load_profile_compatibility_matrix_0_3())
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(matrix)

    def test_shared_core_is_frozen_effect_free_and_conservative(self) -> None:
        matrix = self.matrix()
        core = matrix["shared_core"]
        self.assertEqual(CORE_PRIMITIVES, core["primitive_types"])
        self.assertEqual(CORE_CONSTRUCTORS, core["constructors"])
        self.assertEqual(
            ["structured_block_0_3", "structured_terminator_0_3"],
            core["operation_admission_sets"],
        )
        self.assertEqual(141, len(core["operations"]))
        self.assertEqual([], core["effects"])
        self.assertEqual(
            ["unit", "f32", "f64", "char", "address"],
            matrix["deferred_types"]["primitive_types"],
        )
        self.assertEqual(
            ["slice", "reference", "pointer", "graph", "graph-ref"],
            matrix["deferred_types"]["constructors"],
        )

    def test_profile_extensions_remain_explicitly_deferred(self) -> None:
        matrix = self.matrix()
        rows = {item["id"]: item for item in matrix["profiles"]}
        self.assertEqual(
            ["pure", "hosted", "systems", "freestanding"],
            list(rows),
        )
        for row in rows.values():
            self.assertEqual(
                {
                    "primitive_types": [],
                    "constructors": [],
                    "operations": [],
                    "effects": [],
                },
                row["frozen_extensions"],
            )
        self.assertEqual(
            {
                "result.return",
                "const.char",
                "char.eq",
                "char.lt",
                "char.le",
                "char.gt",
                "char.ge",
                "char.to-u32",
                "char.from-u32",
                # M2 memory-body operations remain outside the 141-op
                # shared freeze even though their registry profiles include pure.
                # This is an exact allowlist, not a wildcard that weakens the gate.
                "const.unit",
                "const.value",
                "mem.static",
                "ref.case",
                "ref.field",
                "ref.index",
                "ref.load",
            } | GRAPH_OPERATIONS | FLOAT_OPERATIONS | SYSTEMS_INTEGER_OPERATIONS | {"call.table","const.f32","const.f64"},
            set(rows["pure"]["deferred_operations"]),
        )
        self.assertIn("hosted-capability-abi", rows["hosted"]["deferred_subjects"])
        self.assertIn("systems-effects", rows["systems"]["deferred_subjects"])
        self.assertIn("reference-pointer-slice", rows["freestanding"]["deferred_subjects"])

    def test_embedding_relation_is_exact_and_no_authority_is_implicit(self) -> None:
        matrix = self.matrix()
        observed = {
            row["source"]: row["targets"]
            for row in matrix["embedding"]
        }
        self.assertEqual(
            {
                "pure": ["pure", "hosted", "systems", "freestanding"],
                "hosted": ["hosted"],
                "systems": ["systems", "freestanding"],
                "freestanding": ["freestanding"],
            },
            observed,
        )
        self.assertTrue(all(not row["ambient_authority"] for row in matrix["profiles"]))

    def test_tampering_or_premature_extension_promotion_is_rejected(self) -> None:
        mutation = copy.deepcopy(self.matrix())
        mutation["profiles"][1]["frozen_extensions"]["effects"].append("fs.read")
        with self.assertRaises(ValidationError):
            validate_profile_compatibility_matrix_0_3(mutation)

        mutation = copy.deepcopy(self.matrix())
        mutation["shared_core"]["operations"].remove("result.ok")
        with self.assertRaises(ValidationError):
            validate_profile_compatibility_matrix_0_3(mutation)


if __name__ == "__main__":
    unittest.main()
