from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from ailig.memory_stateful_program_0_4 import (
    build_memory_stateful_program_0_4,
    build_memory_stateful_value_program_0_4,
    execute_memory_stateful_program_0_4,
    execute_memory_stateful_value_program_0_4,
    validate_memory_stateful_value_program_0_4,
)
from ailig.tests.test_memory_access_plan_0_3 import plan as access_plan_fixture
from ailig.tests.test_structured_memory_schedule_0_4 import fixture as schedule_fixture
from ailig.validator import ValidationError, canonical_hash

ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)
SCHEMA_ROOT = ROOT / "schemas"


def resign(value: dict, field: str) -> None:
    value[field] = canonical_hash(
        {key: member for key, member in value.items() if key != field}
    )


def stateful_value_schema_validator() -> Draft202012Validator:
    registry = Registry()
    target = None
    for filename in (
        "memory-model-0.3.schema.json",
        "typed-module-interface-0.2.schema.json",
        "memory-stateful-program-0.4.schema.json",
        "memory-stateful-value-program-0.4.schema.json",
    ):
        schema = json.loads((SCHEMA_ROOT / filename).read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(
            schema["$id"],
            Resource.from_contents(schema),
        )
        if filename == "memory-stateful-value-program-0.4.schema.json":
            target = schema
    assert target is not None
    return Draft202012Validator(target, registry=registry)


def fixture():
    memory = schedule_fixture()[0]["memory"]
    initial = {
        "regions": [
            {"name": "request", "state": "alive", "initialized": True}
        ],
        "loans": [{"name": "request-view", "state": "active"}],
    }
    operations = [
        {"id": "write", "op": "memory.write", "loan": "request-view"},
        {"id": "read", "op": "memory.read", "loan": "request-view"},
    ]
    return build_memory_stateful_program_0_4(memory, initial, operations)


def value_fixture(
    *,
    initial_state: dict | None = None,
    initial_regions: list[dict] | None = None,
    write_value: int = 7,
):
    access_plan = access_plan_fixture()
    memory = access_plan["program"]["memory"]
    state = initial_state or {
        "regions": [
            {"name": "request", "state": "alive", "initialized": True}
        ],
        "loans": [{"name": "request-view", "state": "active"}],
    }
    operations = [
        {
            "id": "read-before",
            "op": "memory.read",
            "loan": "request-view",
        },
        {"id": "write", "op": "memory.write", "loan": "request-view"},
        {
            "id": "read-after",
            "op": "memory.read",
            "loan": "request-view",
        },
    ]
    stateful = build_memory_stateful_program_0_4(memory, state, operations)
    type_sha256 = access_plan["accesses"][0]["type_sha256"]
    accesses = [
        {
            "operation_id": "read-before",
            "kind": "read",
            "loan": "request-view",
            "type_sha256": type_sha256,
            "offset_bytes": 0,
        },
        {
            "operation_id": "write",
            "kind": "write",
            "loan": "request-view",
            "type_sha256": type_sha256,
            "offset_bytes": 0,
        },
        {
            "operation_id": "read-after",
            "kind": "read",
            "loan": "request-view",
            "type_sha256": type_sha256,
            "offset_bytes": 0,
        },
    ]
    regions = initial_regions or [
        {
            "region": "request",
            "bytes_hex": (5).to_bytes(8, "little", signed=True).hex() + "00" * 16,
        }
    ]
    return build_memory_stateful_value_program_0_4(
        stateful,
        access_plan["interface"],
        access_plan["allocations"],
        accesses,
        regions,
        [{"operation_id": "write", "value": write_value}],
    )


class MemoryStatefulProgram04Tests(unittest.TestCase):
    def rust(self, value, *, value_mode: bool = False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stateful.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            command = (
                "execute-structured-memory-unified-0.4"
                if value_mode
                else "execute-memory-stateful-program-0.4"
            )
            return subprocess.run(
                [str(RUST_BINARY), command, str(path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

    def test_read_write_preserve_explicit_alive_active_state(self):
        value = fixture()
        receipt = execute_memory_stateful_program_0_4(value)
        self.assertEqual(["write", "read"], receipt["trace"])
        self.assertEqual(1, receipt["reads"])
        self.assertEqual(1, receipt["writes"])
        self.assertEqual(receipt["initial_state"], receipt["final_state"])
        if RUST_BINARY.exists():
            process = self.rust(value)
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(receipt, json.loads(process.stdout))

    def test_inactive_loan_cannot_access_persistent_region(self):
        value = fixture()
        initial = deepcopy(value["initial_state"])
        initial["loans"][0]["state"] = "inactive"
        program = build_memory_stateful_program_0_4(
            value["memory"], initial, value["operations"]
        )
        with self.assertRaisesRegex(ValidationError, "loan is not active"):
            execute_memory_stateful_program_0_4(program)
        if RUST_BINARY.exists():
            process = self.rust(program)
            self.assertNotEqual(0, process.returncode)
            self.assertIn("loan is not active", process.stderr)

    def test_final_regions_chain_bytes_into_next_live_iteration(self):
        first_program = value_fixture(write_value=7)
        first = execute_memory_stateful_value_program_0_4(first_program)
        self.assertEqual([5, 7], [item["value"] for item in first["reads"]])
        self.assertEqual(first["initial_state"], first["final_state"])
        self.assertTrue(
            first["final_regions"][0]["bytes_hex"].startswith(
                (7).to_bytes(8, "little", signed=True).hex()
            )
        )

        second_program = value_fixture(
            initial_state=first["final_state"],
            initial_regions=first["final_regions"],
            write_value=9,
        )
        second = execute_memory_stateful_value_program_0_4(second_program)
        self.assertEqual([7, 9], [item["value"] for item in second["reads"]])
        self.assertEqual(second["initial_state"], second["final_state"])
        self.assertTrue(
            second["final_regions"][0]["bytes_hex"].startswith(
                (9).to_bytes(8, "little", signed=True).hex()
            )
        )

        if RUST_BINARY.exists():
            for program, receipt in (
                (first_program, first),
                (second_program, second),
            ):
                process = self.rust(program, value_mode=True)
                self.assertEqual(0, process.returncode, process.stderr)
                self.assertEqual(receipt, json.loads(process.stdout))

    def test_stateful_value_bytes_still_fail_closed_on_capacity(self):
        value = value_fixture()
        value["initial_regions"][0]["bytes_hex"] = "00"
        resign(value, "value_program_sha256")
        with self.assertRaisesRegex(ValidationError, "capacity"):
            execute_memory_stateful_value_program_0_4(value)


    def test_new_persistent_resources_are_materialized_without_escape(self):
        access_plan = access_plan_fixture()
        memory = access_plan["program"]["memory"]
        initial_state = {
            "regions": [
                {"name": "request", "state": "absent", "initialized": False}
            ],
            "loans": [{"name": "request-view", "state": "inactive"}],
        }
        operations = [
            {"id": "create", "op": "memory.create", "region": "request"},
            {"id": "borrow", "op": "memory.borrow", "loan": "request-view"},
            {"id": "write", "op": "memory.write", "loan": "request-view"},
            {"id": "read", "op": "memory.read", "loan": "request-view"},
        ]
        stateful = build_memory_stateful_program_0_4(
            memory,
            initial_state,
            operations,
        )
        type_sha256 = access_plan["accesses"][0]["type_sha256"]
        accesses = [
            {
                "operation_id": identity,
                "kind": kind,
                "loan": "request-view",
                "type_sha256": type_sha256,
                "offset_bytes": 0,
            }
            for identity, kind in (("write", "write"), ("read", "read"))
        ]
        program = build_memory_stateful_value_program_0_4(
            stateful,
            access_plan["interface"],
            access_plan["allocations"],
            accesses,
            [
                {
                    "region": "request",
                    "bytes_hex": "00" * 24,
                }
            ],
            [{"operation_id": "write", "value": 11}],
        )
        receipt = execute_memory_stateful_value_program_0_4(program)
        self.assertEqual(
            [{"name": "request", "state": "alive", "initialized": True}],
            receipt["final_state"]["regions"],
        )
        self.assertEqual(
            [{"name": "request-view", "state": "active"}],
            receipt["final_state"]["loans"],
        )
        self.assertEqual([11], [item["value"] for item in receipt["reads"]])
        self.assertTrue(
            receipt["final_regions"][0]["bytes_hex"].startswith(
                (11).to_bytes(8, "little", signed=True).hex()
            )
        )
        if RUST_BINARY.exists():
            process = self.rust(program, value_mode=True)
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(receipt, json.loads(process.stdout))

    def test_internal_operation_namespace_is_reserved(self):
        value = fixture()
        operations = deepcopy(value["operations"])
        operations[0]["id"] = "ailig.internal.stateful.user"
        with self.assertRaisesRegex(
            ValidationError,
            "reserved stateful internal identifier",
        ):
            build_memory_stateful_program_0_4(
                value["memory"],
                value["initial_state"],
                operations,
            )

    def test_malformed_templates_fail_with_controlled_python_and_rust_errors(self):
        value = value_fixture()
        value["accesses"][0] = None
        resign(value, "value_program_sha256")
        with self.assertRaisesRegex(ValidationError, "template members differ"):
            validate_memory_stateful_value_program_0_4(value)
        if RUST_BINARY.exists():
            process = self.rust(value, value_mode=True)
            self.assertNotEqual(0, process.returncode)
            self.assertIn("template members differ", process.stderr)

    def test_stateful_value_schema_accepts_canonical_envelope(self):
        validator = stateful_value_schema_validator()
        value = value_fixture()
        validator.validate(value)
        tampered = deepcopy(value)
        tampered["unexpected"] = True
        self.assertTrue(list(validator.iter_errors(tampered)))


if __name__ == "__main__":
    unittest.main()