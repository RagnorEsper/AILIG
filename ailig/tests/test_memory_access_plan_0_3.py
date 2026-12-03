from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.memory_access_plan_0_3 import (
    build_memory_access_plan_0_3,
    validate_memory_access_plan_0_3,
)
from ailig.memory_model_0_3 import build_memory_model_0_3
from ailig.memory_program_0_3 import build_memory_program_0_3
from ailig.type_system_0_2 import build_language_type_descriptor
from ailig.typed_module_0_2 import build_typed_module_interface
from ailig.validator import ValidationError, canonical_hash


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def fixture() -> tuple[dict, dict, str]:
    integer = build_language_type_descriptor(
        "hosted", {"kind": "primitive", "name": "i64"}
    )
    boolean = build_language_type_descriptor(
        "hosted", {"kind": "primitive", "name": "bool"}
    )
    function = build_language_type_descriptor(
        "hosted",
        {
            "kind": "function",
            "parameters": [
                {"kind": "primitive", "name": "i64"},
                {"kind": "primitive", "name": "i64"},
            ],
            "result": {"kind": "primitive", "name": "i64"},
            "effects": [],
            "abi": "ailig",
        },
    )
    interface = build_typed_module_interface(
        "example.memory",
        "hosted",
        sorted(
            [boolean, integer, function],
            key=lambda item: item["type_sha256"],
        ),
        [
            {
                "name": "helper",
                "type_sha256": function["type_sha256"],
                "export": False,
            },
            {
                "name": "main",
                "type_sha256": function["type_sha256"],
                "export": True,
            }
        ],
    )
    memory = build_memory_model_0_3(
        "hosted",
        {
            "pointer_bits": 64,
            "endianness": "little",
            "maximum_alignment": 64,
        },
        [
            {
                "name": "request",
                "storage": "stack",
                "lifetime": "lexical",
                "access": "unique",
                "initialization": "initialized",
                "allocation": "implicit-stack",
                "unsafe": False,
            }
        ],
        [
            {
                "name": "request-view",
                "region": "request",
                "access": "unique",
                "lifetime": "lexical",
                "unsafe": False,
            }
        ],
        [
            {
                "type_sha256": integer["type_sha256"],
                "size_bytes": 8,
                "alignment": 8,
                "endianness": "little",
                "representation": "semantic",
                "unsafe": False,
            }
        ],
        [],
    )
    program = build_memory_program_0_3(
        memory,
        [
            {"id": "create", "op": "memory.create", "region": "request"},
            {"id": "borrow", "op": "memory.borrow", "loan": "request-view"},
            {"id": "write", "op": "memory.write", "loan": "request-view"},
            {"id": "read-left", "op": "memory.read", "loan": "request-view"},
            {"id": "read-right", "op": "memory.read", "loan": "request-view"},
            {
                "id": "release-loan",
                "op": "memory.release-loan",
                "loan": "request-view",
            },
            {
                "id": "release-region",
                "op": "memory.release-region",
                "region": "request",
            },
        ],
    )
    return interface, program, integer["type_sha256"]


def plan() -> dict:
    interface, program, integer = fixture()
    return build_memory_access_plan_0_3(
        interface,
        program,
        [allocation(24)],
        [
            {
                "operation_id": "write",
                "kind": "write",
                "loan": "request-view",
                "type_sha256": integer,
                "offset_bytes": 0,
            },
            {
                "operation_id": "read-left",
                "kind": "read",
                "loan": "request-view",
                "type_sha256": integer,
                "offset_bytes": 8,
            },
            {
                "operation_id": "read-right",
                "kind": "read",
                "loan": "request-view",
                "type_sha256": integer,
                "offset_bytes": 16,
            },
        ],
    )


def allocation(capacity: int) -> dict:
    return {
        "region": "request",
        "capacity_bytes": capacity,
        "capability": {
            "id": "request-allocation",
            "allocator": "stack",
            "max_allocations": 1,
            "max_bytes": capacity,
            "alignment": 8,
        },
    }


def shared_capability_plan(
    *,
    max_allocations: int = 2,
    max_bytes: int = 32,
    sequential: bool = False,
) -> dict:
    interface, original, integer = fixture()
    source = original["memory"]
    scratch = {
        "name": "scratch",
        "storage": "stack",
        "lifetime": "lexical",
        "access": "unique",
        "initialization": "initialized",
        "allocation": "implicit-stack",
        "unsafe": False,
    }
    memory = build_memory_model_0_3(
        "hosted",
        source["target"],
        [*source["regions"], scratch],
        source["loans"],
        source["layouts"],
        source["unsafe_operations"],
    )
    operations = deepcopy(original["operations"])
    create_scratch = {
        "id": "create-scratch",
        "op": "memory.create",
        "region": "scratch",
    }
    release_scratch = {
        "id": "release-scratch",
        "op": "memory.release-region",
        "region": "scratch",
    }
    if sequential:
        operations.extend([create_scratch, release_scratch])
    else:
        operations.insert(1, create_scratch)
        operations.append(release_scratch)
    program = build_memory_program_0_3(memory, operations)
    capability = {
        "id": "frame-budget",
        "allocator": "stack",
        "max_allocations": max_allocations,
        "max_bytes": max_bytes,
        "alignment": 8,
    }
    allocations = [
        {
            "region": "request",
            "capacity_bytes": 24,
            "capability": deepcopy(capability),
        },
        {
            "region": "scratch",
            "capacity_bytes": 8,
            "capability": deepcopy(capability),
        },
    ]
    return build_memory_access_plan_0_3(
        interface, program, allocations, plan()["accesses"]
    )


class MemoryAccessPlan03Tests(unittest.TestCase):
    def test_valid_plan_proves_typed_aligned_bounded_accesses(self) -> None:
        value = plan()
        self.assertEqual(value, validate_memory_access_plan_0_3(value))
        self.assertEqual(64, len(value["plan_sha256"]))

    def test_rejects_misalignment_bounds_unknown_type_and_missing_access(self) -> None:
        interface, program, integer = fixture()
        base = [
            {
                "operation_id": "write",
                "kind": "write",
                "loan": "request-view",
                "type_sha256": integer,
                "offset_bytes": 0,
            },
            {
                "operation_id": "read-left",
                "kind": "read",
                "loan": "request-view",
                "type_sha256": integer,
                "offset_bytes": 8,
            },
            {
                "operation_id": "read-right",
                "kind": "read",
                "loan": "request-view",
                "type_sha256": integer,
                "offset_bytes": 16,
            },
        ]
        misaligned = deepcopy(base)
        misaligned[1]["offset_bytes"] = 4
        with self.assertRaisesRegex(ValidationError, "misaligned"):
            build_memory_access_plan_0_3(
                interface, program, [allocation(24)], misaligned
            )
        out_of_bounds = deepcopy(base)
        out_of_bounds[2]["offset_bytes"] = 24
        with self.assertRaisesRegex(ValidationError, "exceeds region bounds"):
            build_memory_access_plan_0_3(
                interface, program, [allocation(24)], out_of_bounds
            )
        unknown = deepcopy(base)
        unknown[0]["type_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValidationError, "not declared"):
            build_memory_access_plan_0_3(
                interface, program, [allocation(16)], unknown
            )
        with self.assertRaisesRegex(ValidationError, "every memory access"):
            build_memory_access_plan_0_3(
                interface, program, [allocation(16)], base[:1]
            )

    def test_allocation_capability_is_bounded_and_region_typed(self) -> None:
        interface, program, integer = fixture()
        accesses = deepcopy(plan()["accesses"])
        over_budget = allocation(24)
        over_budget["capability"]["max_bytes"] = 23
        with self.assertRaisesRegex(ValidationError, "capability budget"):
            build_memory_access_plan_0_3(
                interface, program, [over_budget], accesses
            )
        wrong_allocator = allocation(24)
        wrong_allocator["capability"]["allocator"] = "heap"
        with self.assertRaisesRegex(ValidationError, "region policy"):
            build_memory_access_plan_0_3(
                interface, program, [wrong_allocator], accesses
            )
        bad_alignment = allocation(24)
        bad_alignment["capability"]["alignment"] = 3
        with self.assertRaisesRegex(
            ValidationError, "capability alignment"
        ):
            build_memory_access_plan_0_3(
                interface, program, [bad_alignment], accesses
            )
        invalid = deepcopy(plan())
        invalid["allocations"][0]["capability"]["allocator"] = "heap"
        invalid["plan_sha256"] = canonical_hash(
            {
                key: member
                for key, member in invalid.items()
                if key != "plan_sha256"
            }
        )
        with self.assertRaisesRegex(ValidationError, "region policy"):
            validate_memory_access_plan_0_3(invalid)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "invalid-capability.json"
                path.write_text(json.dumps(invalid), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "validate-memory-access-plan-0.3",
                        str(path),
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )
            self.assertNotEqual(0, completed.returncode)
            self.assertIn("region policy", completed.stderr)

    def test_shared_capability_accounts_allocations_and_bytes(self) -> None:
        value = shared_capability_plan()
        self.assertEqual(
            ["frame-budget", "frame-budget"],
            [
                item["capability"]["id"]
                for item in value["allocations"]
            ],
        )
        with self.assertRaisesRegex(ValidationError, "budget exceeded"):
            shared_capability_plan(max_allocations=1)
        with self.assertRaisesRegex(ValidationError, "budget exceeded"):
            shared_capability_plan(max_bytes=31)
        changed = deepcopy(value)
        changed["allocations"][1]["capability"]["alignment"] = 16
        changed["plan_sha256"] = canonical_hash(
            {
                key: member
                for key, member in changed.items()
                if key != "plan_sha256"
            }
        )
        with self.assertRaisesRegex(ValidationError, "definition differs"):
            validate_memory_access_plan_0_3(changed)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "shared-capability.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "validate-memory-access-plan-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(value, json.loads(completed.stdout))

    def test_revocation_releases_live_capability_budget(self) -> None:
        value = shared_capability_plan(
            max_allocations=1,
            max_bytes=24,
            sequential=True,
        )
        self.assertEqual(
            ["release-region", "create-scratch", "release-scratch"],
            [
                operation["id"]
                for operation in value["program"]["operations"][-3:]
            ],
        )
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "sequential-capability.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "validate-memory-access-plan-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(value, json.loads(completed.stdout))

    @unittest.skipUnless(RUST_BINARY.exists(), "Rust validator has not been built")
    def test_python_and_rust_validation_agree(self) -> None:
        value = plan()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            completed = subprocess.run(
                [str(RUST_BINARY), "validate-memory-access-plan-0.3", str(path)],
                check=True,
                capture_output=True,
                text=True,
            )
        self.assertEqual(value, json.loads(completed.stdout))


if __name__ == "__main__":
    unittest.main()
