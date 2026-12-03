from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.structured_counted_loop_0_4 import (
    build_structured_counted_loop_plan_0_4,
    execute_structured_counted_loop_plan_0_4,
)
from ailig.tests.test_structured_memory_schedule_0_4 import fixture as schedule_fixture
from ailig.validator import ValidationError, canonical_hash

ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def fixture(*, iterations: int = 3, maximum: int = 5) -> dict:
    schedule, _, limits = schedule_fixture(); module = schedule["module"]
    identity = next(body for body in module["bodies"] if body["function"] == "main")["blocks"][0]["parameters"][0]["type_sha256"]
    return build_structured_counted_loop_plan_0_4(
        module, "main",
        [{"type_sha256": identity, "value": 1}, {"type_sha256": identity, "value": 2}],
        0, iterations, maximum, limits,
    )


class StructuredCountedLoop04Tests(unittest.TestCase):
    def _rust(self, value: dict) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "loop.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            return subprocess.run(
                [str(RUST_BINARY), "execute-structured-counted-loop-0.4", str(path)],
                capture_output=True, text=True, encoding="utf-8",
            )

    def test_step_result_becomes_next_typed_state_under_explicit_fuel(self) -> None:
        value = fixture(); receipt = execute_structured_counted_loop_plan_0_4(value)
        self.assertEqual([3, 5, 7], [item["result"]["value"] for item in receipt["executions"]])
        self.assertEqual(7, receipt["final_result"]["value"])
        self.assertEqual(3, receipt["fuel_consumed"])
        self.assertEqual(2, receipt["fuel_remaining"])
        if RUST_BINARY.exists():
            process = self._rust(value)
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(receipt, json.loads(process.stdout))

    def test_zero_iterations_preserve_initial_state(self) -> None:
        receipt = execute_structured_counted_loop_plan_0_4(fixture(iterations=0))
        self.assertEqual([], receipt["executions"])
        self.assertEqual(1, receipt["final_result"]["value"])

    def test_iteration_request_cannot_exceed_declared_fuel(self) -> None:
        with self.assertRaisesRegex(ValidationError, "iteration fuel is invalid"):
            fixture(iterations=6, maximum=5)
        value = fixture(); value["iterations"] = 6
        value["plan_sha256"] = canonical_hash({key: member for key, member in value.items() if key != "plan_sha256"})
        with self.assertRaisesRegex(ValidationError, "iteration fuel is invalid"):
            execute_structured_counted_loop_plan_0_4(value)
        if RUST_BINARY.exists():
            process = self._rust(value)
            self.assertNotEqual(0, process.returncode)
            self.assertIn("iteration fuel is invalid", process.stderr)


if __name__ == "__main__":
    unittest.main()
