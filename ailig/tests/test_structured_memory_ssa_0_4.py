from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.structured_memory_ssa_0_4 import (
    build_structured_memory_ssa_plan_0_4,
    execute_structured_memory_ssa_plan_0_4,
)
from ailig.tests.test_structured_memory_execution_0_3 import fixture as binding_fixture
from ailig.tests.test_structured_memory_unified_0_4 import fixture as unified_fixture
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def fixture(max_iterations: int = 4) -> dict:
    binding = binding_fixture()
    source = {
        "operation_id": "write",
        "source": "return",
        "type_sha256": binding["write_sources"][0]["type_sha256"],
    }
    return build_structured_memory_ssa_plan_0_4(
        unified_fixture(), binding["read_targets"], [source], max_iterations
    )


class StructuredMemorySsa04Tests(unittest.TestCase):
    def _rust(self, value: dict) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ssa.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            return subprocess.run(
                [str(RUST_BINARY), "execute-structured-memory-ssa-0.4", str(path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

    def test_reads_feed_ssa_and_return_value_drives_physical_write(self) -> None:
        receipt = execute_structured_memory_ssa_plan_0_4(fixture())
        self.assertEqual(2, receipt["iterations"])
        self.assertEqual(16, receipt["result"]["value"])
        self.assertEqual(
            [7, 9], [item["value"] for item in receipt["read_bindings"]]
        )
        self.assertEqual(16, receipt["write_bindings"][0]["value"])
        self.assertTrue(
            receipt["unified_receipt"]["final_regions"][0]["bytes_hex"].startswith(
                (16).to_bytes(8, "little", signed=True).hex()
            )
        )
        if RUST_BINARY.exists():
            process = self._rust(fixture())
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(receipt, json.loads(process.stdout))

    def test_iteration_bound_fails_closed_before_unstable_write_is_committed(self) -> None:
        with self.assertRaisesRegex(ValidationError, "did not converge"):
            execute_structured_memory_ssa_plan_0_4(fixture(max_iterations=1))
        if RUST_BINARY.exists():
            process = self._rust(fixture(max_iterations=1))
            self.assertNotEqual(0, process.returncode)
            self.assertIn("did not converge", process.stderr)

    def test_invalid_read_destination_is_rejected(self) -> None:
        value = fixture()
        targets = deepcopy(value["read_targets"])
        targets[0]["parameter"] = "missing"
        with self.assertRaisesRegex(ValidationError, "invalid SSA read target"):
            build_structured_memory_ssa_plan_0_4(
                value["unified_plan"], targets, value["write_sources"]
            )

    def test_missing_live_operation_occurrence_fails_closed_in_both_runtimes(self) -> None:
        value = fixture()
        original = binding_fixture()["write_sources"][0]
        source = {
            **original,
            "occurrence": 1,
        }
        plan = build_structured_memory_ssa_plan_0_4(
            value["unified_plan"], value["read_targets"], [source]
        )
        with self.assertRaisesRegex(ValidationError, "was not executed"):
            execute_structured_memory_ssa_plan_0_4(plan)
        if RUST_BINARY.exists():
            process = self._rust(plan)
            self.assertNotEqual(0, process.returncode)
            self.assertIn("was not executed", process.stderr)


if __name__ == "__main__":
    unittest.main()
