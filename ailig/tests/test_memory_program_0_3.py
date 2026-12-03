from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.memory_model_0_3 import build_memory_model_0_3
from ailig.memory_program_0_3 import (
    build_memory_program_0_3,
    execute_memory_program_0_3,
    validate_memory_execution_receipt_0_3,
    validate_memory_program_0_3,
)
from ailig.validator import ValidationError, canonical_hash


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / "ailig-validator.exe"


def memory(
    *,
    region_access: str = "unique",
    loan_access: str = "unique",
    initialization: str = "initialized",
    unsafe_operations: list[str] | None = None,
) -> dict:
    unsafe = initialization == "uninitialized"
    raw = loan_access == "raw"
    if unsafe_operations is None:
        unsafe_operations = []
        if unsafe:
            unsafe_operations.append("memory.assume-initialized")
        if raw:
            unsafe_operations.append("memory.pointer-dereference")
    return build_memory_model_0_3(
        "systems" if unsafe or raw else "hosted",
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
                "access": region_access,
                "initialization": initialization,
                "allocation": "implicit-stack",
                "unsafe": unsafe,
            }
        ],
        [
            {
                "name": "request-view",
                "region": "request",
                "access": loan_access,
                "lifetime": "lexical",
                "unsafe": raw,
            }
        ],
        [],
        unsafe_operations,
    )


def operations() -> list[dict]:
    return [
        {"id": "create", "op": "memory.create", "region": "request"},
        {"id": "borrow", "op": "memory.borrow", "loan": "request-view"},
        {"id": "write", "op": "memory.write", "loan": "request-view"},
        {"id": "read", "op": "memory.read", "loan": "request-view"},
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
    ]


def raw_program(memory_model: dict, candidate: list[dict]) -> dict:
    unsigned = {
        "schema": "ailig.memory-program/0.3",
        "memory": memory_model,
        "operations": candidate,
        "read_only": True,
    }
    return {**unsigned, "program_sha256": canonical_hash(unsigned)}


class MemoryProgram03Tests(unittest.TestCase):
    @staticmethod
    def rehash(program: dict) -> dict:
        program["program_sha256"] = canonical_hash(
            {
                key: member
                for key, member in program.items()
                if key != "program_sha256"
            }
        )
        return program

    def test_valid_lifecycle_has_content_addressed_receipt(self) -> None:
        program = build_memory_program_0_3(memory(), operations())
        receipt = execute_memory_program_0_3(program)
        self.assertEqual(
            receipt, validate_memory_execution_receipt_0_3(receipt)
        )
        self.assertEqual(
            ["create", "borrow", "write", "read", "release-loan", "release-region"],
            receipt["trace"],
        )
        self.assertEqual((1, 1), (receipt["reads"], receipt["writes"]))
        self.assertEqual(
            [{"name": "request", "state": "released", "initialized": True}],
            receipt["regions"],
        )
        self.assertEqual(
            [{"name": "request-view", "state": "released"}],
            receipt["loans"],
        )

    def test_read_before_initialization_is_rejected(self) -> None:
        candidate = operations()
        del candidate[2]
        with self.assertRaisesRegex(ValidationError, "uninitialized"):
            build_memory_program_0_3(
                memory(initialization="uninitialized"),
                candidate,
            )

    def test_shared_write_and_duplicate_borrow_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "write requires unique"):
            build_memory_program_0_3(
                memory(region_access="shared", loan_access="shared"),
                operations(),
            )
        candidate = operations()
        candidate.insert(
            2,
            {"id": "borrow-again", "op": "memory.borrow", "loan": "request-view"},
        )
        with self.assertRaisesRegex(ValidationError, "already active"):
            build_memory_program_0_3(memory(), candidate)

    def test_disjoint_unique_loans_are_accepted_but_overlap_is_rejected(self) -> None:
        model = memory()
        model["loans"].insert(0, {
            "name": "request-edit", "region": "request", "access": "unique",
            "lifetime": "lexical", "unsafe": False,
        })
        model["memory_sha256"] = canonical_hash({
            key: value for key, value in model.items() if key != "memory_sha256"
        })
        sequential = [
            {"id": "create", "op": "memory.create", "region": "request"},
            {"id": "borrow-edit", "op": "memory.borrow", "loan": "request-edit"},
            {"id": "write", "op": "memory.write", "loan": "request-edit"},
            {"id": "release-edit", "op": "memory.release-loan", "loan": "request-edit"},
            {"id": "borrow-view", "op": "memory.borrow", "loan": "request-view"},
            {"id": "read", "op": "memory.read", "loan": "request-view"},
            {"id": "release-view", "op": "memory.release-loan", "loan": "request-view"},
            {"id": "release-region", "op": "memory.release-region", "region": "request"},
        ]
        program = build_memory_program_0_3(model, sequential)
        receipt = execute_memory_program_0_3(program)
        self.assertEqual(
            ["released", "released"],
            [loan["state"] for loan in receipt["loans"]],
        )
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "sequential-loans.json"
                path.write_text(json.dumps(program), encoding="utf-8")
                rust = subprocess.run(
                    [str(RUST_BINARY), "execute-memory-program-0.3", str(path)],
                    check=True, capture_output=True, text=True,
                )
            self.assertEqual(receipt, json.loads(rust.stdout))
        overlapping = sequential[:2] + [
            {"id": "borrow-view", "op": "memory.borrow", "loan": "request-view"}
        ]
        with self.assertRaisesRegex(ValidationError, "active safe loans alias"):
            build_memory_program_0_3(model, overlapping)

    def test_use_after_release_and_escaping_loan_are_rejected(self) -> None:
        candidate = operations()
        candidate.append(
            {
                "id": "borrow-after-free",
                "op": "memory.borrow",
                "loan": "request-view",
            }
        )
        with self.assertRaisesRegex(ValidationError, "region is not alive"):
            build_memory_program_0_3(memory(), candidate)
        candidate = operations()[:2]
        with self.assertRaisesRegex(ValidationError, "loan .* escapes"):
            build_memory_program_0_3(memory(), candidate)

    def test_tampering_is_rejected_and_rust_receipt_matches(self) -> None:
        program = build_memory_program_0_3(memory(), operations())
        tampered = deepcopy(program)
        tampered["operations"][2]["op"] = "memory.read"
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_memory_program_0_3(tampered)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "memory-program.json"
                path.write_text(json.dumps(program), encoding="utf-8")
                rust = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "execute-memory-program-0.3",
                            str(path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
            self.assertEqual(execute_memory_program_0_3(program), rust)

    def test_negative_lifetimes_have_cross_runtime_parity(self) -> None:
        uninitialized = operations()
        del uninitialized[2]
        duplicate = operations()
        duplicate.insert(
            2,
            {
                "id": "borrow-again",
                "op": "memory.borrow",
                "loan": "request-view",
            },
        )
        use_after_release = operations()
        use_after_release.append(
            {
                "id": "borrow-after-free",
                "op": "memory.borrow",
                "loan": "request-view",
            }
        )
        cases = [
            (
                raw_program(
                    memory(initialization="uninitialized"),
                    uninitialized,
                ),
                "uninitialized",
            ),
            (raw_program(memory(), duplicate), "already active"),
            (
                raw_program(memory(), use_after_release),
                "region is not alive",
            ),
            (
                raw_program(memory(), operations()[:2]),
                "escapes program",
            ),
            (
                raw_program(
                    memory(
                        region_access="shared",
                        loan_access="shared",
                    ),
                    operations(),
                ),
                "write requires unique",
            ),
            (
                raw_program(
                    memory(
                        loan_access="raw",
                        unsafe_operations=["memory.raw-cast"],
                    ),
                    operations(),
                ),
                "raw access requires memory.pointer-dereference",
            ),
        ]
        for index, (program, message) in enumerate(cases):
            with self.subTest(case=index):
                with self.assertRaisesRegex(ValidationError, message):
                    validate_memory_program_0_3(program)
                if RUST_BINARY.exists():
                    with tempfile.TemporaryDirectory() as directory:
                        path = Path(directory) / "invalid.json"
                        path.write_text(
                            json.dumps(program), encoding="utf-8"
                        )
                        rust = subprocess.run(
                            [
                                str(RUST_BINARY),
                                "execute-memory-program-0.3",
                                str(path),
                            ],
                            check=False,
                            capture_output=True,
                            text=True,
                        )
                    self.assertNotEqual(0, rust.returncode)
                    self.assertIn(message, rust.stderr)


if __name__ == "__main__":
    unittest.main()
