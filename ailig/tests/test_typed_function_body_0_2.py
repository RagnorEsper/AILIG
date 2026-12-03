from __future__ import annotations

import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.type_system_0_2 import build_language_type_descriptor
from ailig.cir_executor_0_2 import execute_typed_function_body
from ailig.typed_function_body_0_2 import build_typed_function_body
from ailig.typed_module_0_2 import build_typed_module_interface
from ailig.validator import (
    ValidationError,
    canonical_bytes,
    validate_typed_execution_receipt,
    validate_typed_function_body,
)


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = ROOT.parent
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


class TypedFunctionBody02Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.i64 = build_language_type_descriptor(
            "pure", {"kind": "primitive", "name": "i64"}
        )
        self.boolean = build_language_type_descriptor(
            "pure", {"kind": "primitive", "name": "bool"}
        )
        self.signature = build_language_type_descriptor(
            "pure",
            {
                "kind": "function",
                "parameters": [
                    {"kind": "primitive", "name": "i64"},
                    {"kind": "primitive", "name": "i64"},
                ],
                "result": {"kind": "primitive", "name": "i64"},
                "effects": [],
                "abi": "ailig",
            },
        )
        types = sorted(
            [self.i64, self.boolean, self.signature],
            key=lambda descriptor: descriptor["type_sha256"],
        )
        self.interface = build_typed_module_interface(
            "example.add",
            "pure",
            types,
            [
                {
                    "name": "add",
                    "type_sha256": self.signature["type_sha256"],
                    "export": True,
                }
            ],
        )
        self.parameters = [
            {"name": "a", "type_sha256": self.i64["type_sha256"]},
            {"name": "b", "type_sha256": self.i64["type_sha256"]},
        ]
        self.operations = [
            {
                "id": "sum",
                "op": "arith.add",
                "inputs": [
                    {
                        "name": "left",
                        "type_sha256": self.i64["type_sha256"],
                        "source": "param:a",
                    },
                    {
                        "name": "right",
                        "type_sha256": self.i64["type_sha256"],
                        "source": "param:b",
                    },
                ],
                "outputs": [
                    {"name": "value", "type_sha256": self.i64["type_sha256"]}
                ],
                "effects": [],
            },
            {
                "id": "return",
                "op": "result.return",
                "inputs": [
                    {
                        "name": "value",
                        "type_sha256": self.i64["type_sha256"],
                        "source": "sum:value",
                    }
                ],
                "outputs": [],
                "effects": [],
            },
        ]

    def test_builds_hash_typed_ssa_body(self) -> None:
        body = build_typed_function_body(
            self.interface, "add", self.parameters, self.operations
        )
        self.assertEqual(body, validate_typed_function_body(body))
        self.assertEqual(64, len(body["body_sha256"]))

    def test_rejects_forward_or_unknown_source(self) -> None:
        operations = copy.deepcopy(self.operations)
        operations[0]["inputs"][0]["source"] = "future:value"
        with self.assertRaises(ValidationError):
            build_typed_function_body(self.interface, "add", self.parameters, operations)

    def test_rejects_return_type_mismatch(self) -> None:
        operations = copy.deepcopy(self.operations)
        operations[1]["inputs"][0]["type_sha256"] = self.boolean["type_sha256"]
        with self.assertRaises(ValidationError):
            build_typed_function_body(self.interface, "add", self.parameters, operations)

    def test_rejects_effect_in_pure_core(self) -> None:
        operations = copy.deepcopy(self.operations)
        operations[0]["effects"] = ["io.read"]
        with self.assertRaises(ValidationError):
            build_typed_function_body(self.interface, "add", self.parameters, operations)

    def test_rejects_integer_literal_outside_declared_width(self) -> None:
        u8 = build_language_type_descriptor(
            "pure", {"kind": "primitive", "name": "u8"}
        )
        signature = build_language_type_descriptor(
            "pure",
            {
                "kind": "function",
                "parameters": [],
                "result": {"kind": "primitive", "name": "u8"},
                "effects": [],
                "abi": "ailig",
            },
        )
        interface = build_typed_module_interface(
            "example.byte",
            "pure",
            sorted([u8, signature], key=lambda value: value["type_sha256"]),
            [{"name": "byte", "type_sha256": signature["type_sha256"], "export": True}],
        )
        operations = [
            {
                "id": "constant",
                "op": "const.int",
                "inputs": [{"name": "literal", "type_sha256": u8["type_sha256"], "literal": 256}],
                "outputs": [{"name": "value", "type_sha256": u8["type_sha256"]}],
                "effects": [],
            },
            {
                "id": "return",
                "op": "result.return",
                "inputs": [{"name": "value", "type_sha256": u8["type_sha256"], "source": "constant:value"}],
                "outputs": [],
                "effects": [],
            },
        ]
        with self.assertRaises(ValidationError):
            build_typed_function_body(interface, "byte", [], operations)

    @unittest.skipUnless(RUST_BINARY.exists(), "Rust validator has not been built")
    def test_python_and_rust_build_identical_bytes(self) -> None:
        expected = build_typed_function_body(
            self.interface, "add", self.parameters, self.operations
        )
        with tempfile.TemporaryDirectory() as directory:
            paths = {}
            for name, value in (
                ("interface", self.interface),
                ("parameters", self.parameters),
                ("operations", self.operations),
            ):
                path = Path(directory) / f"{name}.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                paths[name] = path
            completed = subprocess.run(
                [
                    str(RUST_BINARY),
                    "build-typed-function-body",
                    str(paths["interface"]),
                    "add",
                    str(paths["parameters"]),
                    str(paths["operations"]),
                ],
                cwd=REPOSITORY,
                check=True,
                capture_output=True,
                text=True,
            )
        self.assertEqual(canonical_bytes(expected), canonical_bytes(json.loads(completed.stdout)))

    def test_executes_checked_addition_with_bound_receipt(self) -> None:
        body = build_typed_function_body(
            self.interface, "add", self.parameters, self.operations
        )
        arguments = [
            {"name": "a", "type_sha256": self.i64["type_sha256"], "value": 19},
            {"name": "b", "type_sha256": self.i64["type_sha256"], "value": 23},
        ]
        receipt = execute_typed_function_body(body, arguments)
        self.assertEqual(42, receipt["result"]["value"])
        self.assertEqual(["sum", "return"], receipt["trace"])
        self.assertEqual(body["body_sha256"], receipt["body_sha256"])

    def test_checked_addition_rejects_overflow(self) -> None:
        body = build_typed_function_body(
            self.interface, "add", self.parameters, self.operations
        )
        arguments = [
            {"name": "a", "type_sha256": self.i64["type_sha256"], "value": 2**63 - 1},
            {"name": "b", "type_sha256": self.i64["type_sha256"], "value": 1},
        ]
        with self.assertRaises(OverflowError):
            execute_typed_function_body(body, arguments)

    def test_receipt_tampering_is_rejected(self) -> None:
        body = build_typed_function_body(
            self.interface, "add", self.parameters, self.operations
        )
        receipt = execute_typed_function_body(
            body,
            [
                {"name": "a", "type_sha256": self.i64["type_sha256"], "value": 2},
                {"name": "b", "type_sha256": self.i64["type_sha256"], "value": 3},
            ],
        )
        receipt["result"]["value"] = 6
        with self.assertRaises(ValidationError):
            validate_typed_execution_receipt(receipt, body=body)

    @unittest.skipUnless(RUST_BINARY.exists(), "Rust validator has not been built")
    def test_python_and_rust_execution_receipts_are_identical(self) -> None:
        body = build_typed_function_body(
            self.interface, "add", self.parameters, self.operations
        )
        arguments = [
            {"name": "a", "type_sha256": self.i64["type_sha256"], "value": 19},
            {"name": "b", "type_sha256": self.i64["type_sha256"], "value": 23},
        ]
        expected = execute_typed_function_body(body, arguments)
        with tempfile.TemporaryDirectory() as directory:
            body_path = Path(directory) / "body.json"
            arguments_path = Path(directory) / "arguments.json"
            body_path.write_text(json.dumps(body), encoding="utf-8")
            arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
            completed = subprocess.run(
                [
                    str(RUST_BINARY),
                    "execute-typed-function-body",
                    str(body_path),
                    str(arguments_path),
                ],
                cwd=REPOSITORY,
                check=True,
                capture_output=True,
                text=True,
            )
        self.assertEqual(canonical_bytes(expected), canonical_bytes(json.loads(completed.stdout)))


if __name__ == "__main__":
    unittest.main()
