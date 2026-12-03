from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.memory_access_plan_0_3 import build_memory_access_plan_0_3
from ailig.memory_model_0_3 import build_memory_model_0_3
from ailig.memory_program_0_3 import build_memory_program_0_3
from ailig.memory_value_program_0_3 import (
    build_memory_value_program_0_3,
    execute_memory_value_program_0_3,
)
from ailig.tests.test_memory_access_plan_0_3 import (
    plan,
    shared_capability_plan,
)
from ailig.type_system_0_2 import build_language_type_descriptor
from ailig.typed_module_0_2 import build_typed_module_interface
from ailig.validator import ValidationError


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def fixture() -> dict:
    return build_memory_value_program_0_3(
        plan(),
        [{
            "region": "request",
            "bytes_hex": (
                "00" * 8
                + (7).to_bytes(8, "little", signed=True).hex()
                + (9).to_bytes(8, "little", signed=True).hex()
            ),
        }],
        [{"operation_id": "write", "value": 42}],
    )


def record_fixture(*, corrupt_padding: bool = False) -> dict:
    base = plan()
    record = build_language_type_descriptor(
        "hosted",
        {
            "kind": "record",
            "fields": [
                {
                    "name": "active",
                    "type": {"kind": "primitive", "name": "bool"},
                },
                {
                    "name": "count",
                    "type": {"kind": "primitive", "name": "i32"},
                },
            ],
        },
    )
    interface = build_typed_module_interface(
        base["interface"]["module"],
        "hosted",
        sorted(
            [*base["interface"]["types"], record],
            key=lambda item: item["type_sha256"],
        ),
        base["interface"]["functions"],
    )
    source_memory = base["program"]["memory"]
    memory = build_memory_model_0_3(
        "hosted",
        source_memory["target"],
        source_memory["regions"],
        source_memory["loans"],
        sorted(
            [
                *source_memory["layouts"],
                {
                    "type_sha256": record["type_sha256"],
                    "size_bytes": 8,
                    "alignment": 4,
                    "endianness": "little",
                    "representation": "semantic",
                    "unsafe": False,
                },
            ],
            key=lambda item: item["type_sha256"],
        ),
        source_memory["unsafe_operations"],
    )
    program = build_memory_program_0_3(
        memory, base["program"]["operations"]
    )
    access_plan = build_memory_access_plan_0_3(
        interface,
        program,
        [
            {
                "region": "request",
                "capacity_bytes": 16,
                "capability": {
                    "id": "record-allocation",
                    "allocator": "stack",
                    "max_allocations": 1,
                    "max_bytes": 16,
                    "alignment": 8,
                },
            }
        ],
        [
            {
                "operation_id": "write",
                "kind": "write",
                "loan": "request-view",
                "type_sha256": record["type_sha256"],
                "offset_bytes": 0,
            },
            {
                "operation_id": "read-left",
                "kind": "read",
                "loan": "request-view",
                "type_sha256": record["type_sha256"],
                "offset_bytes": 8,
            },
            {
                "operation_id": "read-right",
                "kind": "read",
                "loan": "request-view",
                "type_sha256": record["type_sha256"],
                "offset_bytes": 8,
            },
        ],
    )
    padding = "01" if corrupt_padding else "00"
    initial = "00" * 8 + "01" + padding + "00" * 2 + "fbffffff"
    return build_memory_value_program_0_3(
        access_plan,
        [{"region": "request", "bytes_hex": initial}],
        [{"operation_id": "write", "value": {"active": False, "count": 42}}],
    )


def nested_array_fixture(*, wrong_length: bool = False) -> dict:
    base = plan()
    sample = {
        "kind": "record",
        "fields": [
            {"name": "ok", "type": {"kind": "primitive", "name": "bool"}},
            {"name": "value", "type": {"kind": "primitive", "name": "i32"}},
        ],
    }
    compound = build_language_type_descriptor(
        "hosted",
        {
            "kind": "record",
            "fields": [
                {
                    "name": "active",
                    "type": {"kind": "primitive", "name": "bool"},
                },
                {
                    "name": "samples",
                    "type": {"kind": "array", "element": sample, "length": 2},
                },
                {
                    "name": "total",
                    "type": {"kind": "primitive", "name": "i64"},
                },
            ],
        },
    )
    interface = build_typed_module_interface(
        base["interface"]["module"],
        "hosted",
        sorted(
            [*base["interface"]["types"], compound],
            key=lambda item: item["type_sha256"],
        ),
        base["interface"]["functions"],
    )
    source_memory = base["program"]["memory"]
    memory = build_memory_model_0_3(
        "hosted",
        source_memory["target"],
        source_memory["regions"],
        source_memory["loans"],
        sorted(
            [
                *source_memory["layouts"],
                {
                    "type_sha256": compound["type_sha256"],
                    "size_bytes": 32,
                    "alignment": 8,
                    "endianness": "little",
                    "representation": "semantic",
                    "unsafe": False,
                },
            ],
            key=lambda item: item["type_sha256"],
        ),
        source_memory["unsafe_operations"],
    )
    program = build_memory_program_0_3(
        memory, base["program"]["operations"]
    )
    access_plan = build_memory_access_plan_0_3(
        interface,
        program,
        [
            {
                "region": "request",
                "capacity_bytes": 64,
                "capability": {
                    "id": "compound-allocation",
                    "allocator": "stack",
                    "max_allocations": 1,
                    "max_bytes": 64,
                    "alignment": 8,
                },
            }
        ],
        [
            {
                "operation_id": operation_id,
                "kind": "write" if operation_id == "write" else "read",
                "loan": "request-view",
                "type_sha256": compound["type_sha256"],
                "offset_bytes": 0 if operation_id == "write" else 32,
            }
            for operation_id in ["write", "read-left", "read-right"]
        ],
    )
    stored = (
        "01000000"
        "0100000007000000"
        "00000000f7ffffff"
        "00000000"
        "e803000000000000"
    )
    samples = [{"ok": True, "value": 1}, {"ok": True, "value": 2}]
    if wrong_length:
        samples.pop()
    return build_memory_value_program_0_3(
        access_plan,
        [{"region": "request", "bytes_hex": "00" * 32 + stored}],
        [
            {
                "operation_id": "write",
                "value": {"active": False, "samples": samples, "total": 3},
            }
        ],
    )


class MemoryValueProgram03Tests(unittest.TestCase):
    def test_capability_is_acquired_and_revoked_in_temporal_order(self) -> None:
        receipt = execute_memory_value_program_0_3(fixture())
        self.assertEqual(
            [
                {
                    "operation_id": "create",
                    "capability_id": "request-allocation",
                    "allocator": "stack",
                    "region": "request",
                    "action": "acquired",
                    "capacity_bytes": 24,
                    "live_allocations": 1,
                    "live_bytes": 24,
                },
                {
                    "operation_id": "release-region",
                    "capability_id": "request-allocation",
                    "allocator": "stack",
                    "region": "request",
                    "action": "revoked",
                    "capacity_bytes": 24,
                    "live_allocations": 0,
                    "live_bytes": 0,
                },
            ],
            receipt["capability_events"],
        )

    def test_shared_capability_traces_each_region_independently(self) -> None:
        value = build_memory_value_program_0_3(
            shared_capability_plan(),
            [
                {"region": "request", "bytes_hex": "00" * 24},
                {"region": "scratch", "bytes_hex": "00" * 8},
            ],
            [{"operation_id": "write", "value": 42}],
        )
        receipt = execute_memory_value_program_0_3(value)
        self.assertEqual(
            [
                ("frame-budget", "request", "acquired"),
                ("frame-budget", "scratch", "acquired"),
                ("frame-budget", "request", "revoked"),
                ("frame-budget", "scratch", "revoked"),
            ],
            [
                (
                    event["capability_id"],
                    event["region"],
                    event["action"],
                )
                for event in receipt["capability_events"]
            ],
        )
        self.assertEqual(
            [(1, 24), (2, 32), (1, 8), (0, 0)],
            [
                (event["live_allocations"], event["live_bytes"])
                for event in receipt["capability_events"]
            ],
        )
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "shared-capability-program.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-memory-value-program-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(receipt, json.loads(completed.stdout))
        sequential = build_memory_value_program_0_3(
            shared_capability_plan(
                max_allocations=1,
                max_bytes=24,
                sequential=True,
            ),
            [
                {"region": "request", "bytes_hex": "00" * 24},
                {"region": "scratch", "bytes_hex": "00" * 8},
            ],
            [{"operation_id": "write", "value": 42}],
        )
        self.assertEqual(
            [
                ("request", "acquired"),
                ("request", "revoked"),
                ("scratch", "acquired"),
                ("scratch", "revoked"),
            ],
            [
                (event["region"], event["action"])
                for event in execute_memory_value_program_0_3(
                    sequential
                )["capability_events"]
            ],
        )
        self.assertEqual(
            [(1, 24), (0, 0), (1, 8), (0, 0)],
            [
                (event["live_allocations"], event["live_bytes"])
                for event in execute_memory_value_program_0_3(
                    sequential
                )["capability_events"]
            ],
        )

    def test_executes_primitive_bytes_with_target_endianness(self) -> None:
        receipt = execute_memory_value_program_0_3(fixture())
        self.assertEqual([7, 9], [
            item["value"] for item in receipt["reads"]
        ])
        self.assertEqual(
            (
                "2a00000000000000"
                + (7).to_bytes(8, "little", signed=True).hex()
                + (9).to_bytes(8, "little", signed=True).hex()
            ),
            receipt["final_regions"][0]["bytes_hex"],
        )
        self.assertEqual(64, len(receipt["execution_sha256"]))

    def test_rejects_wrong_initial_size_and_integer_overflow(self) -> None:
        with self.assertRaisesRegex(ValidationError, "capacity"):
            build_memory_value_program_0_3(
                plan(),
                [{"region": "request", "bytes_hex": "00"}],
                [{"operation_id": "write", "value": 42}],
            )
        with self.assertRaisesRegex(ValidationError, "declared width"):
            build_memory_value_program_0_3(
                plan(),
                [{"region": "request", "bytes_hex": "00" * 24}],
                [{"operation_id": "write", "value": 2**63}],
            )

    def test_semantic_record_has_canonical_padding_and_rust_parity(self) -> None:
        value = record_fixture()
        receipt = execute_memory_value_program_0_3(value)
        self.assertEqual(
            {"active": True, "count": -5},
            receipt["reads"][0]["value"],
        )
        self.assertTrue(
            receipt["final_regions"][0]["bytes_hex"].startswith(
                "000000002a000000"
            )
        )
        with self.assertRaisesRegex(ValidationError, "padding must be zero"):
            execute_memory_value_program_0_3(
                record_fixture(corrupt_padding=True)
            )
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "record-program.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-memory-value-program-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(receipt, json.loads(completed.stdout))

    def test_nested_record_array_layout_and_rust_parity(self) -> None:
        value = nested_array_fixture()
        receipt = execute_memory_value_program_0_3(value)
        expected = {
            "active": True,
            "samples": [
                {"ok": True, "value": 7},
                {"ok": False, "value": -9},
            ],
            "total": 1000,
        }
        self.assertEqual(expected, receipt["reads"][0]["value"])
        self.assertEqual(expected, receipt["reads"][1]["value"])
        self.assertTrue(
            receipt["final_regions"][0]["bytes_hex"].startswith(
                "00000000"
                "0100000001000000"
                "0100000002000000"
                "000000000300000000000000"
            )
        )
        with self.assertRaisesRegex(
            ValidationError, "array value length differs"
        ):
            nested_array_fixture(wrong_length=True)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "nested-array-program.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "execute-memory-value-program-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(receipt, json.loads(completed.stdout))

    @unittest.skipUnless(RUST_BINARY.exists(), "Rust validator has not been built")
    def test_python_and_rust_receipts_are_identical(self) -> None:
        value = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "value-program.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            completed = subprocess.run(
                [
                    str(RUST_BINARY),
                    "execute-memory-value-program-0.3",
                    str(path),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        self.assertEqual(
            execute_memory_value_program_0_3(value),
            json.loads(completed.stdout),
        )


if __name__ == "__main__":
    unittest.main()
