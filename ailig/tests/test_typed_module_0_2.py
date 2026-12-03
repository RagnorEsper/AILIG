from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.type_system_0_2 import build_language_type_descriptor
from ailig.typed_module_0_2 import build_typed_module_interface
from ailig.validator import ValidationError, canonical_bytes, validate_typed_module_interface


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = ROOT.parent
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)


def function_type(name: str, *, exported_effect: str | None = None) -> dict:
    effects = [] if exported_effect is None else [exported_effect]
    return build_language_type_descriptor(
        "hosted",
        {
            "kind": "function",
            "parameters": [{"kind": "primitive", "name": "i64"}],
            "result": {"kind": "primitive", "name": "i64"},
            "effects": effects,
            "abi": "ailig",
        },
    )


class TypedModule02Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.identity = function_type("compute")
        self.types = [self.identity]
        self.functions = [
            {
                "name": "compute",
                "type_sha256": self.identity["type_sha256"],
                "export": True,
            }
        ]

    def test_builds_closed_type_environment(self) -> None:
        module = build_typed_module_interface(
            "example.compute", "hosted", self.types, self.functions
        )
        self.assertEqual(module, validate_typed_module_interface(module))
        self.assertEqual(64, len(module["module_sha256"]))

    def test_rejects_unresolved_function_type(self) -> None:
        functions = [{**self.functions[0], "type_sha256": "0" * 64}]
        with self.assertRaises(ValidationError):
            build_typed_module_interface("example.compute", "hosted", self.types, functions)

    def test_rejects_cross_profile_descriptor(self) -> None:
        pure = build_language_type_descriptor(
            "pure",
            {
                "kind": "function",
                "parameters": [],
                "result": {"kind": "primitive", "name": "unit"},
                "effects": [],
                "abi": "ailig",
            },
        )
        functions = [{"name": "main", "type_sha256": pure["type_sha256"], "export": True}]
        with self.assertRaises(ValidationError):
            build_typed_module_interface("example.compute", "hosted", [pure], functions)

    def test_rejects_unreferenced_function_type(self) -> None:
        second = build_language_type_descriptor(
            "hosted",
            {
                "kind": "function",
                "parameters": [],
                "result": {"kind": "primitive", "name": "unit"},
                "effects": [],
                "abi": "ailig",
            },
        )
        types = sorted([self.identity, second], key=lambda value: value["type_sha256"])
        with self.assertRaises(ValidationError):
            build_typed_module_interface("example.compute", "hosted", types, self.functions)

    @unittest.skipUnless(RUST_BINARY.exists(), "Rust validator has not been built")
    def test_python_and_rust_build_identical_bytes(self) -> None:
        expected = build_typed_module_interface(
            "example.compute", "hosted", self.types, self.functions
        )
        with tempfile.TemporaryDirectory() as directory:
            types_path = Path(directory) / "types.json"
            functions_path = Path(directory) / "functions.json"
            types_path.write_text(json.dumps(self.types), encoding="utf-8")
            functions_path.write_text(json.dumps(self.functions), encoding="utf-8")
            completed = subprocess.run(
                [
                    str(RUST_BINARY),
                    "build-typed-module-interface",
                    "example.compute",
                    "hosted",
                    str(types_path),
                    str(functions_path),
                ],
                cwd=REPOSITORY,
                check=True,
                capture_output=True,
                text=True,
            )
        self.assertEqual(canonical_bytes(expected), canonical_bytes(json.loads(completed.stdout)))


if __name__ == "__main__":
    unittest.main()
