from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.function_module_0_2 import encode_function_module_0_2
from ailig.linked_execution_outcome_0_2 import (
    build_linked_execution_limits_0_2,
    execute_linked_module_outcome_0_2,
    validate_linked_execution_limits_0_2,
    validate_linked_execution_outcome_0_2,
)
from ailig.linked_module_0_2 import build_linked_module_0_2
from ailig.semantic_ir import decode_semantic_function_module
from ailig.validator import ValidationError


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "conformance" / "function_module_0_2.json"
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig-validator.exe" if os.name == "nt" else "ailig-validator")


class LinkedExecutionOutcome02Tests(unittest.TestCase):
    def setUp(self) -> None:
        semantic = decode_semantic_function_module(
            json.loads(
                (ROOT / "conformance" / "function_module_0_2.json").read_text(
                    encoding="utf-8"
                )
            )
        )
        interface, bodies = encode_function_module_0_2(semantic)
        self.linked = build_linked_module_0_2(interface, bodies)
        parameters = bodies["wrapper"]["parameters"]
        self.arguments = [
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

    def outcome(self, depth: int, operations: int, trace: int):
        limits = build_linked_execution_limits_0_2(depth, operations, trace)
        return execute_linked_module_outcome_0_2(
            self.linked, "wrapper", self.arguments, limits
        )

    def test_success_binds_limits_and_receipt(self) -> None:
        outcome = self.outcome(2, 4, 4)
        self.assertEqual(outcome["status"], "succeeded")
        self.assertEqual(outcome["receipt"]["result"]["value"], 42)
        self.assertIs(outcome, validate_linked_execution_outcome_0_2(outcome))

    def test_resource_failures_have_stable_codes(self) -> None:
        for limits, code in [
            ((1, 4, 4), "call_depth_exceeded"),
            ((2, 2, 4), "operation_budget_exceeded"),
            ((2, 4, 2), "trace_budget_exceeded"),
        ]:
            with self.subTest(code=code):
                outcome = self.outcome(*limits)
                self.assertEqual(outcome["status"], "failed")
                self.assertEqual(
                    outcome["failure"], {"phase": "resource", "code": code}
                )
        for limits, code in [
            (
                build_linked_execution_limits_0_2(2, 4, 4, 7, 20),
                "argument_bytes_exceeded",
            ),
            (
                build_linked_execution_limits_0_2(2, 4, 4, 8, 19),
                "live_value_bytes_exceeded",
            ),
        ]:
            with self.subTest(code=code):
                outcome = execute_linked_module_outcome_0_2(
                    self.linked, "wrapper", self.arguments, limits
                )
                self.assertEqual(
                    outcome["failure"], {"phase": "resource", "code": code}
                )

    def test_invalid_arguments_are_typed_without_host_text(self) -> None:
        limits = build_linked_execution_limits_0_2(2, 4, 4)
        outcome = execute_linked_module_outcome_0_2(
            self.linked, "wrapper", self.arguments[:1], limits
        )
        self.assertEqual(
            outcome["failure"],
            {"phase": "validation", "code": "invalid_arguments"},
        )

    def test_overflow_inside_callee_is_typed_at_linked_boundary(self) -> None:
        limits = build_linked_execution_limits_0_2(2, 4, 4)
        arguments = [
            {**self.arguments[0], "value": 2_147_483_647},
            {**self.arguments[1], "value": 1},
        ]
        outcome = execute_linked_module_outcome_0_2(
            self.linked, "wrapper", arguments, limits
        )
        self.assertEqual(
            outcome["failure"],
            {"phase": "execution", "code": "arithmetic_overflow"},
        )

    def test_limit_tampering_is_rejected(self) -> None:
        limits = build_linked_execution_limits_0_2(2, 4, 4)
        altered = deepcopy(limits)
        altered["max_operations"] = 5
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_linked_execution_limits_0_2(altered)

    def test_python_and_rust_outcomes_are_identical(self) -> None:
        cases = [
            (self.arguments, (2, 4, 4)),
            (self.arguments, (1, 4, 4)),
            (self.arguments, (2, 2, 4)),
            (self.arguments, (2, 4, 2)),
            (self.arguments, (2, 4, 4, 7, 20)),
            (self.arguments, (2, 4, 4, 8, 19)),
            (self.arguments[:1], (2, 4, 4)),
            (
                [
                    {**self.arguments[0], "value": 2_147_483_647},
                    {**self.arguments[1], "value": 1},
                ],
                (2, 4, 4),
            ),
        ]
        for arguments, raw_limits in cases:
            with self.subTest(arguments=len(arguments), limits=raw_limits):
                limits = build_linked_execution_limits_0_2(*raw_limits)
                expected = execute_linked_module_outcome_0_2(
                    self.linked, "wrapper", arguments, limits
                )
                with tempfile.TemporaryDirectory() as directory:
                    arguments_path = Path(directory) / "arguments.json"
                    limits_path = Path(directory) / "limits.json"
                    arguments_path.write_text(
                        json.dumps(arguments), encoding="utf-8"
                    )
                    limits_path.write_text(json.dumps(limits), encoding="utf-8")
                    rust = json.loads(
                        subprocess.run(
                            [
                                str(RUST_BINARY),
                                "execute-linked-outcome-0.2",
                                str(FIXTURE),
                                "wrapper",
                                str(arguments_path),
                                str(limits_path),
                            ],
                            check=True,
                            capture_output=True,
                            text=True,
                        ).stdout
                    )
                self.assertEqual(expected, rust)


if __name__ == "__main__":
    unittest.main()
