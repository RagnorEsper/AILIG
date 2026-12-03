from __future__ import annotations

import json
import os
import subprocess
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.function_module_0_2 import encode_function_module_0_2
from ailig.linked_execution_outcome_0_2 import (
    build_linked_execution_limits_0_2,
    execute_linked_module_outcome_0_2,
)
from ailig.linked_execution_requirements_0_2 import (
    build_linked_execution_requirements_0_2,
    validate_linked_execution_requirements_0_2,
)
from ailig.linked_module_0_2 import build_linked_module_0_2
from ailig.semantic_ir import decode_semantic_function_module
from ailig.validator import ValidationError


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "conformance" / "function_module_0_2.json"
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig-validator.exe" if os.name == "nt" else "ailig-validator")


class LinkedExecutionRequirements02Tests(unittest.TestCase):
    def setUp(self) -> None:
        semantic = decode_semantic_function_module(
            json.loads(
                (ROOT / "conformance" / "function_module_0_2.json").read_text(
                    encoding="utf-8"
                )
            )
        )
        interface, self.bodies = encode_function_module_0_2(semantic)
        self.linked = build_linked_module_0_2(interface, self.bodies)

    def test_derives_exact_cost_for_each_export(self) -> None:
        requirements = build_linked_execution_requirements_0_2(self.linked)
        self.assertEqual(
            requirements["entrypoints"],
            [
                {
                    "name": "main",
                    "call_depth": 1,
                    "operations": 2,
                    "trace_entries": 2,
                    "argument_bytes": 17,
                    "peak_live_value_bytes": 25,
                },
                {
                    "name": "wrapper",
                    "call_depth": 2,
                    "operations": 4,
                    "trace_entries": 4,
                    "argument_bytes": 8,
                    "peak_live_value_bytes": 20,
                },
            ],
        )
        self.assertIs(
            requirements,
            validate_linked_execution_requirements_0_2(requirements),
        )

    def test_exact_derived_limits_are_sufficient(self) -> None:
        requirement = build_linked_execution_requirements_0_2(self.linked)[
            "entrypoints"
        ][1]
        limits = build_linked_execution_limits_0_2(
            requirement["call_depth"],
            requirement["operations"],
            requirement["trace_entries"],
            requirement["argument_bytes"],
            requirement["peak_live_value_bytes"],
        )
        parameters = self.bodies["wrapper"]["parameters"]
        arguments = [
            {**parameters[0], "value": 20},
            {**parameters[1], "value": 22},
        ]
        outcome = execute_linked_module_outcome_0_2(
            self.linked, "wrapper", arguments, limits
        )
        self.assertEqual(outcome["status"], "succeeded")
        self.assertEqual(len(outcome["receipt"]["trace"]), 4)

    def test_tampering_is_rejected(self) -> None:
        requirements = build_linked_execution_requirements_0_2(self.linked)
        altered = deepcopy(requirements)
        altered["entrypoints"][1]["operations"] += 1
        with self.assertRaises(ValidationError):
            validate_linked_execution_requirements_0_2(altered)

    def test_python_and_rust_derive_identical_requirements(self) -> None:
        expected = build_linked_execution_requirements_0_2(self.linked)
        rust = json.loads(
            subprocess.run(
                [
                    str(RUST_BINARY),
                    "derive-linked-requirements-0.2",
                    str(FIXTURE),
                ],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
        )
        self.assertEqual(expected, rust)


if __name__ == "__main__":
    unittest.main()
