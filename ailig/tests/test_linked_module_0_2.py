from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.function_module_0_2 import encode_function_module_0_2
from ailig.linked_executor_0_2 import (
    execute_linked_module_0_2,
    validate_linked_execution_receipt_0_2,
)
from ailig.linked_module_0_2 import (
    build_linked_module_0_2,
    validate_linked_module_0_2,
)
from ailig.semantic_ir import decode_semantic_function_module
from ailig.validator import ValidationError


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "conformance" / "function_module_0_2.json"
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig-validator.exe" if os.name == "nt" else "ailig-validator")


class LinkedModule02Tests(unittest.TestCase):
    def setUp(self) -> None:
        semantic = decode_semantic_function_module(
            json.loads(FIXTURE.read_text(encoding="utf-8"))
        )
        self.interface, self.bodies = encode_function_module_0_2(semantic)
        self.linked = build_linked_module_0_2(self.interface, self.bodies)

    def test_links_exact_body_closure_and_is_deterministic(self) -> None:
        self.assertIs(self.linked, validate_linked_module_0_2(self.linked))
        self.assertEqual(
            self.linked,
            build_linked_module_0_2(self.interface, self.bodies),
        )
        self.assertEqual(
            [body["function"] for body in self.linked["bodies"]],
            ["helper", "main", "wrapper"],
        )

    def test_executes_pure_call_with_qualified_trace(self) -> None:
        parameters = self.bodies["wrapper"]["parameters"]
        receipt = execute_linked_module_0_2(
            self.linked,
            "wrapper",
            [
                {
                    "name": parameters[0]["name"],
                    "type_sha256": parameters[0]["type_sha256"],
                    "value": 20,
                },
                {
                    "name": parameters[1]["name"],
                    "type_sha256": parameters[1]["type_sha256"],
                    "value": 22,
                },
            ],
        )
        self.assertEqual(receipt["result"]["value"], 42)
        self.assertEqual(
            receipt["trace"],
            [
                "wrapper.value",
                "helper.value",
                "helper.return",
                "wrapper.return",
            ],
        )
        self.assertEqual(receipt["effects"], [])
        self.assertIs(
            receipt,
            validate_linked_execution_receipt_0_2(receipt, linked=self.linked),
        )
        tampered = deepcopy(receipt)
        tampered["result"]["value"] = 41
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_linked_execution_receipt_0_2(
                tampered, linked=self.linked
            )

    def test_rejects_missing_body_and_tampering(self) -> None:
        missing = deepcopy(self.linked)
        missing["bodies"].pop(0)
        with self.assertRaisesRegex(ValidationError, "exactly cover"):
            validate_linked_module_0_2(missing)
        tampered = deepcopy(self.linked)
        tampered["linked_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_linked_module_0_2(tampered)

    def test_python_and_rust_link_identical_bytes(self) -> None:
        rust = json.loads(
            subprocess.run(
                [str(RUST_BINARY), "link-function-module-0.2", str(FIXTURE)],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
        )
        self.assertEqual(self.linked, rust)

    def test_python_and_rust_execute_identical_receipt(self) -> None:
        parameters = self.bodies["wrapper"]["parameters"]
        arguments = [
            {
                "name": parameters[0]["name"],
                "type_sha256": parameters[0]["type_sha256"],
                "value": 20,
            },
            {
                "name": parameters[1]["name"],
                "type_sha256": parameters[1]["type_sha256"],
                "value": 22,
            },
        ]
        expected = execute_linked_module_0_2(
            self.linked, "wrapper", arguments
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arguments.json"
            path.write_text(json.dumps(arguments), encoding="utf-8")
            rust = json.loads(
                subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-linked-function-module-0.2",
                        str(FIXTURE),
                        "wrapper",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout
            )
        self.assertEqual(expected, rust)


if __name__ == "__main__":
    unittest.main()
