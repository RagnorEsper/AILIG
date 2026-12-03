from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.memory_model_0_3 import build_memory_model_0_3
from ailig.structured_memory_conditional_loop_0_4 import (
    build_structured_memory_conditional_loop_plan_0_4,
    build_structured_memory_stateful_loop_plan_0_4,
    execute_structured_memory_conditional_loop_plan_0_4,
    execute_structured_memory_stateful_loop_plan_0_4,
)
from ailig.structured_memory_loop_invariant_0_4 import (
    build_structured_memory_loop_invariant_plan_0_4,
)
from ailig.structured_memory_schedule_0_4 import build_structured_memory_schedule_0_4
from ailig.tests.test_memory_access_plan_0_3 import plan as access_plan_fixture
from ailig.tests.test_structured_conditional_loop_0_4 import fixture as loop_fixture
from ailig.tests.test_structured_memory_schedule_0_4 import fixture as memory_fixture
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def fixture(memory_type_sha256: str | None = None):
    loop = loop_fixture()
    memory = memory_fixture()[0]["memory"]
    if memory_type_sha256 is not None:
        memory = build_memory_model_0_3(
            memory["profile"],
            memory["target"],
            memory["regions"],
            memory["loans"],
            [
                {**layout, "type_sha256": memory_type_sha256}
                for layout in memory["layouts"]
            ],
            memory["unsafe_operations"],
        )
    placement = {
        "operation": {
            "id": "write-state",
            "op": "memory.write",
            "loan": "request-view",
        },
        "function": "step",
        "block": "entry",
        "event": "before-operation",
        "anchor": "value",
        "occurrence": 0,
        "order": 0,
    }
    schedule = build_structured_memory_schedule_0_4(loop["module"], memory, [placement])
    initial = {
        "regions": [{"name": "request", "state": "alive", "initialized": True}],
        "loans": [{"name": "request-view", "state": "active"}],
    }
    invariant = build_structured_memory_loop_invariant_plan_0_4(schedule, initial)
    return build_structured_memory_conditional_loop_plan_0_4(loop, invariant)


def stateful_fixture():
    loop = loop_fixture()
    integer = loop["arguments"][loop["state_index"]]["type_sha256"]
    guarded = fixture(memory_type_sha256=integer)
    access_plan = access_plan_fixture()
    accesses = [
        {
            "operation_id": "write-state",
            "kind": "write",
            "loan": "request-view",
            "type_sha256": integer,
            "offset_bytes": 0,
        }
    ]
    initial_regions = [
        {
            "region": "request",
            "bytes_hex": (99).to_bytes(8, "little", signed=True).hex() + "00" * 16,
        }
    ]
    return build_structured_memory_stateful_loop_plan_0_4(
        guarded,
        guarded["loop"]["module"]["interface"],
        access_plan["allocations"],
        accesses,
        initial_regions,
        "write-state",
    )


class StructuredMemoryConditionalLoop04Tests(unittest.TestCase):
    def rust(self, value):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory-loop.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            return subprocess.run(
                [
                    str(RUST_BINARY),
                    "execute-structured-memory-conditional-loop-0.4",
                    str(path),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

    def test_executed_module_is_guarded_by_persistent_memory_proof(self):
        value = fixture()
        outcome = execute_structured_memory_conditional_loop_plan_0_4(value)
        self.assertEqual("completed", outcome["status"])
        self.assertEqual(3, outcome["fuel_consumed"])
        self.assertEqual(
            outcome["memory_proof_sha256"], outcome["memory_proof"]["proof_sha256"]
        )
        self.assertEqual(
            outcome["loop_execution_sha256"],
            outcome["loop_outcome"]["execution_sha256"],
        )
        if RUST_BINARY.exists():
            process = self.rust(value)
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(outcome, json.loads(process.stdout))

    def test_stateful_loop_writes_each_step_and_chains_physical_bytes(self):
        value = stateful_fixture()
        outcome = execute_structured_memory_stateful_loop_plan_0_4(value)
        self.assertEqual("completed", outcome["status"])
        self.assertEqual(3, outcome["fuel_consumed"])
        self.assertEqual(
            [1, 2, 3],
            [item["written_value"]["value"] for item in outcome["iterations"]],
        )
        self.assertEqual(outcome["final_result"]["value"], 3)
        self.assertTrue(
            outcome["final_regions"][0]["bytes_hex"].startswith(
                (3).to_bytes(8, "little", signed=True).hex()
            )
        )
        self.assertEqual(
            value["loop"]["memory_invariant"]["initial_state"],
            outcome["final_state"],
        )
        if RUST_BINARY.exists():
            process = self.rust(value)
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(outcome, json.loads(process.stdout))

    def test_invariant_for_different_module_is_rejected(self):
        value = fixture()
        other = loop_fixture(namespace="loop.other")
        value["loop"] = other
        from ailig.validator import canonical_hash

        value["plan_sha256"] = canonical_hash(
            {key: member for key, member in value.items() if key != "plan_sha256"}
        )
        with self.assertRaisesRegex(
            ValidationError, "must prove the executed loop module"
        ):
            execute_structured_memory_conditional_loop_plan_0_4(value)


if __name__ == "__main__":
    unittest.main()
