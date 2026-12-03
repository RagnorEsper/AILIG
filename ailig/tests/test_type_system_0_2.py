from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.type_system_0_2 import build_language_type_descriptor
from ailig.validator import ValidationError, canonical_bytes, validate_language_type_descriptor


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = ROOT.parent
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if __import__("os").name == "nt" else "ailig-validator"
)


class TypeSystem02Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.systems_record = {
            "kind": "record",
            "fields": [
                {
                    "name": "buffer",
                    "type": {
                        "kind": "pointer",
                        "address_space": "memory",
                        "mutable": True,
                        "target": {"kind": "primitive", "name": "u8"},
                    },
                },
                {
                    "name": "result",
                    "type": {
                        "kind": "result",
                        "ok": {"kind": "primitive", "name": "i32"},
                        "error": {"kind": "primitive", "name": "i32"},
                    },
                },
            ],
        }

    def test_builds_recursive_systems_type(self) -> None:
        descriptor = build_language_type_descriptor("systems", self.systems_record)
        self.assertEqual("ailig.language-type-descriptor/0.2", descriptor["schema"])
        self.assertEqual(64, len(descriptor["type_sha256"]))
        self.assertEqual(descriptor, validate_language_type_descriptor(descriptor))

    def test_rejects_pointer_outside_systems_profiles(self) -> None:
        pointer = {
            "kind": "pointer",
            "address_space": "memory",
            "mutable": False,
            "target": {"kind": "primitive", "name": "u8"},
        }
        with self.assertRaises(ValidationError):
            build_language_type_descriptor("hosted", pointer)

    def test_rejects_unsorted_named_members(self) -> None:
        record = {
            "kind": "record",
            "fields": [
                {"name": "z", "type": {"kind": "primitive", "name": "u8"}},
                {"name": "a", "type": {"kind": "primitive", "name": "u8"}},
            ],
        }
        with self.assertRaises(ValidationError):
            build_language_type_descriptor("pure", record)

    def test_rejects_effectful_pure_function(self) -> None:
        function = {
            "kind": "function",
            "parameters": [],
            "result": {"kind": "primitive", "name": "unit"},
            "effects": ["io.read"],
            "abi": "ailig",
        }
        with self.assertRaises(ValidationError):
            build_language_type_descriptor("pure", function)

    @unittest.skipUnless(RUST_BINARY.exists(), "Rust validator has not been built")
    def test_python_and_rust_build_identical_bytes(self) -> None:
        expected = build_language_type_descriptor("systems", self.systems_record)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "type.json"
            path.write_text(json.dumps(self.systems_record), encoding="utf-8")
            completed = subprocess.run(
                [str(RUST_BINARY), "build-language-type-descriptor", "systems", str(path)],
                cwd=REPOSITORY,
                check=True,
                capture_output=True,
                text=True,
            )
        actual = json.loads(completed.stdout)
        self.assertEqual(canonical_bytes(expected), canonical_bytes(actual))


if __name__ == "__main__":
    unittest.main()
