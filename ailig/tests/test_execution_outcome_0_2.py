from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.execution_outcome_0_2 import (
    execute_typed_function_body_outcome,
    validate_typed_execution_outcome,
)
from ailig.g_parser import compile_g_0_2


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig-validator.exe" if os.name == "nt" else "ailig-validator")
OVERFLOW = "ailig 0.1\nmodule outcomes.overflow\nprofile pure\nlet left:i32 = 2147483647\nlet right:i32 = 1\nlet value:i32 = arith.add left right\nreturn value\n"
SUCCESS = "ailig 0.1\nmodule outcomes.success\nprofile pure\nlet value:i32 = 42\nreturn value\n"


class ExecutionOutcomeTests(unittest.TestCase):
    def test_success_and_failures_are_structured_and_hash_bound(self) -> None:
        _, success_body = compile_g_0_2(SUCCESS)
        success = execute_typed_function_body_outcome(success_body, [])
        self.assertEqual("succeeded", success["status"])
        self.assertIsNone(success["failure"])
        self.assertEqual(42, success["receipt"]["result"]["value"])
        self.assertIs(success, validate_typed_execution_outcome(success))

        _, overflow_body = compile_g_0_2(OVERFLOW)
        overflow = execute_typed_function_body_outcome(overflow_body, [])
        self.assertEqual(
            {"phase": "execution", "code": "arithmetic_overflow", "operation": "value"},
            overflow["failure"],
        )
        self.assertIsNone(overflow["receipt"])
        self.assertIs(overflow, validate_typed_execution_outcome(overflow))

        invalid_arguments = execute_typed_function_body_outcome(
            success_body, [{"name": "unexpected", "type_sha256": "0" * 64, "value": 1}]
        )
        self.assertEqual("invalid_arguments", invalid_arguments["failure"]["code"])

        invalid_body = json.loads(json.dumps(success_body))
        invalid_body["body_sha256"] = "0" * 64
        rejected = execute_typed_function_body_outcome(invalid_body, [])
        self.assertEqual("invalid_body", rejected["failure"]["code"])

    def test_python_and_rust_outcomes_are_identical(self) -> None:
        self.assertTrue(RUST_BINARY.exists(), f"Rust validator is not built: {RUST_BINARY}")
        for name, source, arguments in [
            ("success", SUCCESS, []),
            ("overflow", OVERFLOW, []),
        ]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                _, body = compile_g_0_2(source)
                body_path = Path(directory) / "body.json"
                arguments_path = Path(directory) / "arguments.json"
                body_path.write_text(json.dumps(body), encoding="utf-8")
                arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
                remote = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "execute-typed-function-body-outcome",
                            str(body_path),
                            str(arguments_path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
                self.assertEqual(
                    execute_typed_function_body_outcome(body, arguments), remote
                )


if __name__ == "__main__":
    unittest.main()
