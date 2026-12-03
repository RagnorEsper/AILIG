from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.bounded_execution_outcome_0_3 import (
    execute_typed_function_body_outcome_0_3,
)
from ailig.bounded_executor_0_3 import execute_typed_function_body_0_3
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError, compile_g_bounded_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def _rust(body, arguments, *, outcome: bool = False):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "body.json"
        path.write_text(json.dumps(body), encoding="utf-8")
        command = (
            "execute-bounded-outcome-0.3"
            if outcome
            else "execute-bounded-body-0.3"
        )
        return subprocess.run(
            [
                str(RUST_BINARY),
                command,
                str(path),
                json.dumps(arguments),
                "1024",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )


def _binary(opcode: str, result_type: str = "i64"):
    source = f"""ailig 0.3
module signed.binary
profile pure
export fn calculate(left:i64, right:i64) -> {result_type}
  let value:{result_type} = {opcode} left right
  return value
end
"""
    _, bodies = compile_g_bounded_0_3(source)
    return bodies["calculate"]


def _literal(value: int):
    source = f"""ailig 0.3
module signed.literal
profile pure
export fn value() -> i64
  let result:i64 = {value}
  return result
end
"""
    _, bodies = compile_g_bounded_0_3(source)
    return bodies["value"]


class BoundedSignedArithmetic03Tests(unittest.TestCase):
    def test_i64_literals_cover_both_boundaries(self) -> None:
        minimum = -(2**63)
        maximum = 2**63 - 1
        self.assertEqual(
            minimum,
            execute_typed_function_body_0_3(_literal(minimum), [])["result"]["value"],
        )
        self.assertEqual(
            maximum,
            execute_typed_function_body_0_3(_literal(maximum), [])["result"]["value"],
        )

    def test_i64_literal_outside_range_is_rejected_fail_closed(self) -> None:
        for value in (2**63, -(2**63) - 1):
            with self.subTest(value=value):
                with self.assertRaisesRegex(BoundedSyntaxError, "integer outside i64"):
                    _literal(value)

    def test_i64_checked_arithmetic(self) -> None:
        cases = [
            ("i64.add.checked", -9, 4, -5),
            ("i64.sub.checked", -9, 4, -13),
            ("i64.mul.checked", -9, 4, -36),
            ("i64.div.checked", -7, 3, -2),
            ("i64.div.checked", 7, -3, -2),
            ("i64.div.checked", -7, -3, 2),
        ]
        for opcode, left, right, expected in cases:
            with self.subTest(opcode=opcode, left=left, right=right):
                receipt = execute_typed_function_body_0_3(_binary(opcode), [left, right])
                self.assertEqual(expected, receipt["result"]["value"])

    def test_i64_checked_overflow_is_total_failure(self) -> None:
        cases = [
            ("i64.add.checked", 2**63 - 1, 1),
            ("i64.sub.checked", -(2**63), 1),
            ("i64.mul.checked", 2**62, 2),
            ("i64.div.checked", -(2**63), -1),
        ]
        for opcode, left, right in cases:
            with self.subTest(opcode=opcode, left=left, right=right):
                with self.assertRaisesRegex(ValidationError, "i64 arithmetic overflow"):
                    execute_typed_function_body_0_3(_binary(opcode), [left, right])

    def test_i64_division_by_zero_is_total_failure(self) -> None:
        with self.assertRaisesRegex(ValidationError, "i64 division by zero"):
            execute_typed_function_body_0_3(_binary("i64.div.checked"), [1, 0])

    def test_i64_comparisons(self) -> None:
        cases = [
            ("i64.eq", -1, -1, True),
            ("i64.lt", -2, 1, True),
            ("i64.le", -2, -2, True),
            ("i64.gt", 1, -2, True),
            ("i64.ge", -2, -2, True),
        ]
        for opcode, left, right, expected in cases:
            with self.subTest(opcode=opcode, left=left, right=right):
                receipt = execute_typed_function_body_0_3(_binary(opcode, "bool"), [left, right])
                self.assertIs(expected, receipt["result"]["value"])

    def test_i64_runtime_arguments_enforce_type_and_range(self) -> None:
        for argument in (2**63, -(2**63) - 1):
            with self.subTest(argument=argument):
                with self.assertRaisesRegex(ValidationError, "integer outside i64"):
                    execute_typed_function_body_0_3(
                        _binary("i64.add.checked"), [argument, 0]
                    )
        with self.assertRaisesRegex(ValidationError, "literal must be an i64 integer"):
            execute_typed_function_body_0_3(
                _binary("i64.add.checked"), [True, 0]
            )


    def test_python_and_rust_cover_complete_signed_surface(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        successful = [
            (_literal(-(2**63)), []),
            (_literal(2**63 - 1), []),
            (_binary("i64.add.checked"), [-9, 4]),
            (_binary("i64.sub.checked"), [-9, 4]),
            (_binary("i64.mul.checked"), [-9, 4]),
            (_binary("i64.div.checked"), [-7, 3]),
            (_binary("i64.div.checked"), [7, -3]),
            (_binary("i64.div.checked"), [-7, -3]),
            (_binary("i64.eq", "bool"), [-1, -1]),
            (_binary("i64.lt", "bool"), [-2, 1]),
            (_binary("i64.le", "bool"), [-2, -2]),
            (_binary("i64.gt", "bool"), [1, -2]),
            (_binary("i64.ge", "bool"), [-2, -2]),
        ]
        for body, arguments in successful:
            with self.subTest(operation=body["operations"][0]["op"], arguments=arguments):
                expected = execute_typed_function_body_0_3(
                    body,
                    arguments,
                    max_live_capacity_bytes=1024,
                )
                process = _rust(body, arguments)
                self.assertEqual(0, process.returncode, process.stderr)
                self.assertEqual(expected, json.loads(process.stdout))

        failures = [
            (_binary("i64.add.checked"), [2**63 - 1, 1]),
            (_binary("i64.sub.checked"), [-(2**63), 1]),
            (_binary("i64.mul.checked"), [2**62, 2]),
            (_binary("i64.div.checked"), [-(2**63), -1]),
            (_binary("i64.div.checked"), [1, 0]),
        ]
        for body, arguments in failures:
            with self.subTest(operation=body["operations"][0]["op"], arguments=arguments):
                expected = execute_typed_function_body_outcome_0_3(
                    body,
                    arguments,
                    max_live_capacity_bytes=1024,
                )
                process = _rust(body, arguments, outcome=True)
                self.assertEqual(0, process.returncode, process.stderr)
                self.assertEqual(expected, json.loads(process.stdout))


if __name__ == "__main__":
    unittest.main()