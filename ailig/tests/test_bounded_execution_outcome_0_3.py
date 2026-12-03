from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.bounded_execution_outcome_0_3 import execute_typed_function_body_outcome_0_3, validate_bounded_execution_outcome_0_3
from ailig.tests.test_typed_function_body_0_3 import valid_body

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")


class BoundedExecutionOutcome03Tests(unittest.TestCase):
    def test_success_embeds_receipt(self) -> None:
        outcome = execute_typed_function_body_outcome_0_3(valid_body(), ["a", "b"], max_live_capacity_bytes=32)
        self.assertEqual("succeeded", outcome["status"])
        self.assertEqual("ab", outcome["receipt"]["result"]["value"])
        validate_bounded_execution_outcome_0_3(outcome, valid_body())

    def test_wrong_arity_is_structured(self) -> None:
        outcome = execute_typed_function_body_outcome_0_3(valid_body(), ["a"], max_live_capacity_bytes=32)
        self.assertEqual({"phase": "arguments", "code": "wrong_arity", "detail": "argument count differs from parameters"}, outcome["failure"])

    def test_invalid_argument_and_resource_failure_are_distinct(self) -> None:
        invalid = execute_typed_function_body_outcome_0_3(valid_body(), ["123456789", ""], max_live_capacity_bytes=64)
        limited = execute_typed_function_body_outcome_0_3(valid_body(), ["", ""], max_live_capacity_bytes=31)
        self.assertEqual(("arguments", "invalid_value"), (invalid["failure"]["phase"], invalid["failure"]["code"]))
        self.assertEqual(("resources", "capacity_exceeded"), (limited["failure"]["phase"], limited["failure"]["code"]))

    def test_invalid_body_binds_actual_input_hash(self) -> None:
        body = valid_body(); body["operations"][0]["op"] = "unknown"
        outcome = execute_typed_function_body_outcome_0_3(body, [], max_live_capacity_bytes=32)
        self.assertEqual("invalid_body", outcome["failure"]["code"])
        self.assertNotEqual(outcome["body_input_sha256"], outcome["body_sha256"])

    def test_tampered_outcome_is_rejected(self) -> None:
        body = valid_body(); outcome = execute_typed_function_body_outcome_0_3(body, ["a", "b"], max_live_capacity_bytes=32)
        tampered = deepcopy(outcome); tampered["status"] = "failed"
        with self.assertRaisesRegex(ValueError, "mismatch"):
            validate_bounded_execution_outcome_0_3(tampered, body)

    def test_python_and_rust_total_outcomes_are_identical(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        body = valid_body()
        scenarios = [(["olá", " mundo"], 32), (["a"], 32), (["123456789", ""], 64), (["", ""], 31)]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "body.json"; path.write_text(json.dumps(body), encoding="utf-8")
            for arguments, limit in scenarios:
                with self.subTest(arguments=arguments, limit=limit):
                    expected = execute_typed_function_body_outcome_0_3(body, arguments, max_live_capacity_bytes=limit)
                    result = subprocess.run([str(AILIG_BINARY), "execute-bounded-outcome-0.3", str(path), json.dumps(arguments, ensure_ascii=False), str(limit)], capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(0, result.returncode, result.stderr)
                    self.assertEqual(expected, json.loads(result.stdout))


if __name__ == "__main__":
    unittest.main()
