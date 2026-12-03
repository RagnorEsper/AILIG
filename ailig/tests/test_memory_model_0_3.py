from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.memory_model_0_3 import (
    build_memory_model_0_3,
    validate_memory_model_0_3,
)
from ailig.validator import ValidationError, canonical_hash

ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / "ailig-validator.exe"


class MemoryModel03Tests(unittest.TestCase):
    def safe(self) -> dict:
        return build_memory_model_0_3(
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
                    "access": "shared",
                    "lifetime": "lexical",
                    "unsafe": False,
                }
            ],
            [
                {
                    "type_sha256": "0" * 64,
                    "size_bytes": 16,
                    "alignment": 8,
                    "endianness": "little",
                    "representation": "semantic",
                    "unsafe": False,
                }
            ],
            [],
        )

    @staticmethod
    def rehash(value: dict) -> dict:
        value["memory_sha256"] = canonical_hash(
            {
                key: member for key, member in value.items()
                if key != "memory_sha256"
            }
        )
        return value

    def test_safe_contract_is_content_addressed(self) -> None:
        contract = self.safe()
        self.assertIs(contract, validate_memory_model_0_3(contract))
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "memory.json"
                path.write_text(json.dumps(contract), encoding="utf-8")
                rust = json.loads(
                    subprocess.run(
                        [
                            str(RUST_BINARY),
                            "validate-memory-model-0.3",
                            str(path),
                        ],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
            self.assertEqual(contract, rust)
        tampered = deepcopy(contract)
        tampered["target"]["pointer_bits"] = 32
        with self.assertRaisesRegex(ValidationError, "identity mismatch"):
            validate_memory_model_0_3(tampered)

    def test_multiple_safe_loan_declarations_are_temporally_checked(self) -> None:
        contract = self.safe()
        contract["loans"] = [
            {
                "name": "request-edit",
                "region": "request",
                "access": "unique",
                "lifetime": "lexical",
                "unsafe": False,
            },
            *contract["loans"],
        ]
        contract = self.rehash(contract)
        self.assertEqual(contract, validate_memory_model_0_3(contract))
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "memory.json"
                path.write_text(json.dumps(contract), encoding="utf-8")
                rust = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "validate-memory-model-0.3",
                        str(path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
            self.assertEqual(contract, json.loads(rust.stdout))

    def test_unique_loan_requires_unique_region(self) -> None:
        contract = self.safe()
        contract["regions"][0]["access"] = "shared"
        contract["loans"][0]["access"] = "unique"
        contract = self.rehash(contract)
        with self.assertRaisesRegex(
            ValidationError, "unique loan requires a unique region"
        ):
            validate_memory_model_0_3(contract)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "memory.json"
                path.write_text(json.dumps(contract), encoding="utf-8")
                rust = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "validate-memory-model-0.3",
                        str(path),
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )
            self.assertNotEqual(0, rust.returncode)
            self.assertIn("unique loan requires a unique region", rust.stderr)

    def test_uninitialized_memory_requires_systems_unsafe_boundary(self) -> None:
        contract = self.safe()
        contract["regions"][0].update(
            initialization="uninitialized", unsafe=True
        )
        contract["unsafe_operations"] = ["memory.assume-initialized"]
        with self.assertRaisesRegex(ValidationError, "unavailable"):
            validate_memory_model_0_3(self.rehash(contract))
        contract["profile"] = "systems"
        self.assertIs(
            contract,
            validate_memory_model_0_3(self.rehash(contract)),
        )

    def test_physical_layout_requires_systems_profile(self) -> None:
        contract = self.safe()
        contract["layouts"][0].update(representation="c", unsafe=True)
        with self.assertRaisesRegex(ValidationError, "physical layout"):
            validate_memory_model_0_3(self.rehash(contract))

    def test_every_unsafe_memory_form_requires_explicit_boundary(self) -> None:
        contract = self.safe()
        contract["profile"] = "systems"
        contract["loans"][0].update(access="raw", unsafe=True)
        contract = self.rehash(contract)
        with self.assertRaisesRegex(ValidationError, "explicit boundary"):
            validate_memory_model_0_3(contract)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "memory.json"
                path.write_text(json.dumps(contract), encoding="utf-8")
                rust = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "validate-memory-model-0.3",
                        str(path),
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )
            self.assertNotEqual(0, rust.returncode)
            self.assertIn("explicit boundary", rust.stderr)

        contract = self.safe()
        contract["profile"] = "systems"
        contract["layouts"][0].update(representation="c", unsafe=True)
        with self.assertRaisesRegex(ValidationError, "explicit boundary"):
            validate_memory_model_0_3(self.rehash(contract))


if __name__ == "__main__":
    unittest.main()
