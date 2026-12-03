from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.structured_control_flow_0_3 import (
    build_structured_function_body_0_3,
)
from ailig.structured_linked_module_0_3 import (
    build_structured_linked_module_0_3,
)
from ailig.structured_memory_binding_0_3 import (
    build_structured_memory_binding_0_3,
    validate_structured_memory_binding_0_3,
)
from ailig.tests.test_memory_access_plan_0_3 import plan
from ailig.validator import ValidationError, canonical_hash


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def fixture() -> dict:
    access_plan = plan()
    interface = access_plan["interface"]
    integer = next(
        descriptor["type_sha256"]
        for descriptor in interface["types"]
        if descriptor["type"] == {"kind": "primitive", "name": "i64"}
    )
    helper = build_structured_function_body_0_3(
        interface,
        "helper",
        "entry",
        [
            {
                "name": "entry",
                "parameters": [
                    {"name": "left", "type_sha256": integer},
                    {"name": "right", "type_sha256": integer},
                ],
                "operations": [
                    {
                        "id": "sum",
                        "op": "arith.add",
                        "inputs": [
                            {
                                "name": "left",
                                "type_sha256": integer,
                                "source": "param:left",
                            },
                            {
                                "name": "right",
                                "type_sha256": integer,
                                "source": "param:right",
                            },
                        ],
                        "outputs": [
                            {"name": "value", "type_sha256": integer}
                        ],
                        "effects": [],
                    },
                ],
                "terminator": {
                    "kind": "return",
                    "value": {
                        "source": "sum:value",
                        "type_sha256": integer,
                    },
                },
            }
        ],
    )
    body = build_structured_function_body_0_3(
        interface,
        "main",
        "entry",
        [
            {
                "name": "entry",
                "parameters": [
                    {"name": "left", "type_sha256": integer},
                    {"name": "right", "type_sha256": integer},
                ],
                "operations": [
                    {
                        "id": "answer",
                        "op": "const.int",
                        "inputs": [
                            {
                                "name": "literal",
                                "type_sha256": integer,
                                "literal": 42,
                            }
                        ],
                        "outputs": [
                            {"name": "value", "type_sha256": integer}
                        ],
                        "effects": [],
                    }
                ],
                "terminator": {
                    "kind": "jump",
                    "target": "next",
                    "arguments": [
                        {"source": "param:left", "type_sha256": integer},
                        {"source": "param:right", "type_sha256": integer},
                    ],
                },
            },
            {
                "name": "next",
                "parameters": [
                    {"name": "left", "type_sha256": integer},
                    {"name": "right", "type_sha256": integer},
                ],
                "operations": [
                    {
                        "id": "result",
                        "op": "call.pure",
                        "callee": "helper",
                        "inputs": [
                            {
                                "name": "left",
                                "type_sha256": integer,
                                "source": "param:left",
                            },
                            {
                                "name": "right",
                                "type_sha256": integer,
                                "source": "param:right",
                            },
                        ],
                        "outputs": [
                            {"name": "value", "type_sha256": integer}
                        ],
                        "effects": [],
                    },
                ],
                "terminator": {
                    "kind": "return",
                    "value": {
                        "source": "result:value",
                        "type_sha256": integer,
                    },
                },
            }
        ],
    )
    module = build_structured_linked_module_0_3(
        interface, {"helper": helper, "main": body}
    )
    return build_structured_memory_binding_0_3(
        module, access_plan, "main", "entry"
    )


def rehash(value: dict) -> dict:
    value["binding_sha256"] = canonical_hash(
        {
            key: member
            for key, member in value.items()
            if key != "binding_sha256"
        }
    )
    return value


class StructuredMemoryBinding03Tests(unittest.TestCase):
    def test_binds_every_temporal_step_to_one_linear_entry_block(self) -> None:
        value = fixture()
        self.assertEqual(
            value, validate_structured_memory_binding_0_3(value)
        )
        self.assertEqual(
            list(range(7)),
            [placement["position"] for placement in value["placements"]],
        )

    def test_rejects_wrong_order_missing_block_and_interface_substitution(self) -> None:
        wrong_order = deepcopy(fixture())
        wrong_order["placements"][1]["position"] = 2
        with self.assertRaisesRegex(ValidationError, "program order"):
            validate_structured_memory_binding_0_3(rehash(wrong_order))
        missing = deepcopy(fixture())
        missing["placements"][0]["block"] = "missing"
        with self.assertRaisesRegex(ValidationError, "block is absent"):
            validate_structured_memory_binding_0_3(rehash(missing))
        substituted = deepcopy(fixture())
        substituted["access_plan"]["interface"]["module"] = "other"
        with self.assertRaises(ValidationError):
            validate_structured_memory_binding_0_3(rehash(substituted))

    @unittest.skipUnless(RUST_BINARY.exists(), "Rust validator has not been built")
    def test_python_and_rust_validation_agree(self) -> None:
        value = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binding.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            completed = subprocess.run(
                [
                    str(RUST_BINARY),
                    "validate-structured-memory-binding-0.3",
                    str(path),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        self.assertEqual(value, json.loads(completed.stdout))


if __name__ == "__main__":
    unittest.main()
