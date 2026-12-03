from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.structured_memory_join_0_4 import prove_structured_memory_joins_0_4
from ailig.structured_memory_schedule_0_4 import build_structured_memory_schedule_0_4
from ailig.tests.test_structured_memory_execution_0_3 import joined_write_fixture
from ailig.tests.test_structured_memory_schedule_0_4 import fixture as schedule_fixture
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def fixture(*, asymmetric: bool = False) -> dict:
    module = joined_write_fixture(take_true=True, declared=7)["binding"]["module"]
    memory = schedule_fixture()[0]["memory"]
    placements = [
        {"operation": {"id": "create", "op": "memory.create", "region": "request"}, "function": "main", "block": "entry", "event": "before-operation", "anchor": "choose", "occurrence": 0, "order": 0},
        {"operation": {"id": "borrow", "op": "memory.borrow", "loan": "request-view"}, "function": "main", "block": "entry", "event": "after-operation", "anchor": "choose", "occurrence": 0, "order": 0},
        {"operation": {"id": "write-left", "op": "memory.write", "loan": "request-view"}, "function": "main", "block": "left-path", "event": "before-terminator", "anchor": "jump", "occurrence": 0, "order": 0},
        {"operation": {"id": "release-loan", "op": "memory.release-loan", "loan": "request-view"}, "function": "main", "block": "join", "event": "before-terminator", "anchor": "return", "occurrence": 0, "order": 0},
        {"operation": {"id": "release-region", "op": "memory.release-region", "region": "request"}, "function": "main", "block": "join", "event": "after-terminator", "anchor": "return", "occurrence": 0, "order": 0},
    ]
    if asymmetric:
        placements.append({"operation": {"id": "release-left", "op": "memory.release-loan", "loan": "request-view"}, "function": "main", "block": "left-path", "event": "before-terminator", "anchor": "jump", "occurrence": 0, "order": 1})
    if not asymmetric:
        placements.append({"operation": {"id": "write-right", "op": "memory.write", "loan": "request-view"}, "function": "main", "block": "right-path", "event": "before-terminator", "anchor": "jump", "occurrence": 0, "order": 0})
    placements.sort(key=lambda item: (item["function"], item["block"], item["event"], item["anchor"], item["occurrence"], item["order"]))
    return build_structured_memory_schedule_0_4(module, memory, placements)


class StructuredMemoryJoin04Tests(unittest.TestCase):
    def _rust(self, schedule: dict) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "join.json"
            path.write_text(json.dumps(schedule), encoding="utf-8")
            return subprocess.run(
                [str(RUST_BINARY), "prove-structured-memory-joins-0.4", str(path)],
                capture_output=True, text=True, encoding="utf-8",
            )

    def test_equal_temporal_states_merge_at_diamond_join(self) -> None:
        schedule = fixture(); proof = prove_structured_memory_joins_0_4(schedule)
        self.assertEqual(1, len(proof["joins"]))
        self.assertEqual("join", proof["joins"][0]["block"])
        self.assertEqual(["left-path", "right-path"], proof["joins"][0]["predecessors"])
        self.assertEqual("active", proof["joins"][0]["state"]["loans"][0]["state"])
        self.assertEqual("released", proof["exit_states"][0]["regions"][0]["state"])
        if RUST_BINARY.exists():
            process = self._rust(schedule)
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(proof, json.loads(process.stdout))

    def test_loan_state_mismatch_is_rejected_at_join(self) -> None:
        with self.assertRaisesRegex(ValidationError, "states differ at control-flow join"):
            schedule = fixture(asymmetric=True); prove_structured_memory_joins_0_4(schedule)
        if RUST_BINARY.exists():
            process = self._rust(schedule)
            self.assertNotEqual(0, process.returncode)
            self.assertIn("states differ at control-flow join", process.stderr)

    def test_all_static_branch_paths_must_close_authority(self) -> None:
        from ailig.tests.test_structured_memory_schedule_0_4 import branch_fixture
        schedule, _, _ = branch_fixture()
        with self.assertRaisesRegex(ValidationError, "escapes entrypoint"):
            prove_structured_memory_joins_0_4(schedule)
        if RUST_BINARY.exists():
            process = self._rust(schedule)
            self.assertNotEqual(0, process.returncode)
            self.assertIn("escapes entrypoint", process.stderr)

    def test_authority_flows_through_call_and_back_to_caller(self) -> None:
        schedule, _, _ = schedule_fixture()
        proof = prove_structured_memory_joins_0_4(schedule)
        self.assertEqual(
            [{"caller": "main", "block": "next", "operation": "result", "callee": "helper"}],
            proof["calls"],
        )
        self.assertEqual("released", proof["exit_states"][0]["loans"][0]["state"])
        if RUST_BINARY.exists():
            process = self._rust(schedule)
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(proof, json.loads(process.stdout))


if __name__ == "__main__":
    unittest.main()
