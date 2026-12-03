from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.bounded_executor_0_3 import execute_typed_function_body_0_3
from ailig.g_bounded_parser_0_3 import compile_g_bounded_0_3
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3, format_g_structured_0_3
from ailig.structured_executor_0_3 import execute_structured_function_body_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3


ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig.exe" if os.name == "nt" else "ailig"
)

SOURCE = "ailig 0.3\nmodule structured.char\nprofile pure\nexport fn compare() -> bool\n  block entry()\n    let left:char = char\"A\"\n    let right:char = char\"é\"\n    let less:bool = char.lt left right\n    return less\nend\nexport fn decode-invalid() -> option<char>\n  block entry()\n    let scalar:u32 = 55296\n    let decoded:option<char> = char.from-u32 scalar\n    return decoded\nend\nexport fn decode-valid() -> option<char>\n  block entry()\n    let scalar:u32 = 128512\n    let decoded:option<char> = char.from-u32 scalar\n    return decoded\nend\nexport fn encode() -> u32\n  block entry()\n    let value:char = char\"😀\"\n    let scalar:u32 = char.to-u32 value\n    return scalar\nend\nexport fn literal() -> char\n  block entry()\n    let value:char = char\"é\"\n    return value\nend\n"


BOUNDED_SOURCE = """ailig 0.3
module bounded.char
profile pure
export fn encode() -> u32
  let value:char = char"😀"
  let scalar:u32 = char.to-u32 value
  return scalar
end
export fn less() -> bool
  let left:char = char"A"
  let right:char = char"é"
  let result:bool = char.lt left right
  return result
end
export fn literal() -> char
  let value:char = char"é"
  return value
end
"""


class CharLanguage03Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.interface, self.bodies, self.linked = compile_g_structured_0_3(SOURCE)
        self.limits = build_structured_linked_execution_limits_0_3(
            8, 100, 100, 64, 256
        )

    def run_python(self, entrypoint: str) -> object:
        return execute_structured_linked_module_0_3(
            self.linked, entrypoint, [], self.limits
        )["result"]["value"]


    def test_bounded_frontend_and_runtime_match_rust(self) -> None:
        self.assertTrue(
            AILIG_BINARY.exists(),
            f"AILIG binary is not built: {AILIG_BINARY}",
        )
        interface, bodies = compile_g_bounded_0_3(BOUNDED_SOURCE)
        expected = {
            "encode": 128512,
            "less": True,
            "literal": "é",
        }
        for name, expected_value in expected.items():
            with self.subTest(name=name):
                receipt = execute_typed_function_body_0_3(
                    bodies[name],
                    [],
                    max_live_capacity_bytes=32,
                )
                self.assertEqual(expected_value, receipt["result"]["value"])

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_path = root / "bounded-char.ailig"
            source_path.write_bytes(BOUNDED_SOURCE.encode("utf-8"))
            compiled = subprocess.run(
                [str(AILIG_BINARY), "compile-g-bounded-0.3", str(source_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(0, compiled.returncode, compiled.stderr)
            self.assertEqual(
                {"interface": interface, "bodies": bodies},
                json.loads(compiled.stdout),
            )

            for name in expected:
                with self.subTest(rust_entrypoint=name):
                    body_path = root / f"{name}.json"
                    body_path.write_text(json.dumps(bodies[name]), encoding="utf-8")
                    process = subprocess.run(
                        [
                            str(AILIG_BINARY),
                            "execute-bounded-body-0.3",
                            str(body_path),
                            "[]",
                            "32",
                        ],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                    )
                    self.assertEqual(0, process.returncode, process.stderr)
                    self.assertEqual(
                        execute_typed_function_body_0_3(
                            bodies[name], [], max_live_capacity_bytes=32
                        ),
                        json.loads(process.stdout),
                    )


    def test_direct_structured_runtime_matches_linked_and_rust(self) -> None:
        self.assertTrue(
            AILIG_BINARY.exists(),
            f"AILIG binary is not built: {AILIG_BINARY}",
        )
        expected = {
            "compare": True,
            "decode-invalid": {"case": "none"},
            "decode-valid": {"case": "some", "value": "😀"},
            "encode": 128512,
            "literal": "é",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            arguments_path = root / "arguments.json"
            arguments_path.write_text("[]", encoding="utf-8")
            for name, expected_value in expected.items():
                with self.subTest(entrypoint=name):
                    direct = execute_structured_function_body_0_3(
                        self.bodies[name],
                        [],
                    )
                    self.assertEqual(expected_value, direct["result"]["value"])
                    self.assertEqual(
                        expected_value,
                        self.run_python(name),
                    )

                    body_path = root / f"{name}.json"
                    body_path.write_text(
                        json.dumps(self.bodies[name]),
                        encoding="utf-8",
                    )
                    process = subprocess.run(
                        [
                            str(AILIG_BINARY),
                            "execute-structured-0.3",
                            str(body_path),
                            str(arguments_path),
                        ],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                    )
                    self.assertEqual(0, process.returncode, process.stderr)
                    self.assertEqual(direct, json.loads(process.stdout))

    def test_source_literal_comparison_and_scalar_conversions_execute(self) -> None:
        self.assertEqual(True, self.run_python("compare"))
        self.assertEqual({"case": "none"}, self.run_python("decode-invalid"))
        self.assertEqual(
            {"case": "some", "value": "😀"},
            self.run_python("decode-valid"),
        )
        self.assertEqual(128512, self.run_python("encode"))
        self.assertEqual("é", self.run_python("literal"))

    def test_char_literals_fail_closed(self) -> None:
        for literal in ('char""', 'char"ab"', 'char"\\ud800"', 'char"\\udfff"'):
            with self.subTest(literal=literal):
                invalid = SOURCE.replace('char"é"', literal, 1)
                with self.assertRaisesRegex(Exception, "char"):
                    compile_g_structured_0_3(invalid)

    def test_formatter_is_idempotent_and_preserves_valid_unicode_source(self) -> None:
        formatted = format_g_structured_0_3(SOURCE)
        self.assertEqual(formatted, format_g_structured_0_3(formatted))
        self.assertIn('char"😀"', formatted)
        self.assertIn('char"é"', formatted)

    def test_python_and_rust_compile_and_execute_identically(self) -> None:
        self.assertTrue(
            AILIG_BINARY.exists(),
            f"AILIG binary is not built: {AILIG_BINARY}",
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_path = root / "char.ailig"
            source_path.write_bytes(SOURCE.encode("utf-8"))

            compiled = subprocess.run(
                [
                    str(AILIG_BINARY),
                    "compile-g-structured-0.3",
                    str(source_path),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(0, compiled.returncode, compiled.stderr)
            self.assertEqual(
                {
                    "interface": self.interface,
                    "bodies": self.bodies,
                    "linked": self.linked,
                },
                json.loads(compiled.stdout),
            )

            linked_path = root / "linked.json"
            limits_path = root / "limits.json"
            arguments_path = root / "arguments.json"
            linked_path.write_text(json.dumps(self.linked), encoding="utf-8")
            limits_path.write_text(json.dumps(self.limits), encoding="utf-8")
            arguments_path.write_text("[]", encoding="utf-8")

            for entrypoint in (
                "compare",
                "decode-invalid",
                "decode-valid",
                "encode",
                "literal",
            ):
                with self.subTest(entrypoint=entrypoint):
                    process = subprocess.run(
                        [
                            str(AILIG_BINARY),
                            "execute-structured-linked-bounded-0.3",
                            str(linked_path),
                            entrypoint,
                            str(arguments_path),
                            str(limits_path),
                        ],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                    )
                    self.assertEqual(0, process.returncode, process.stderr)
                    python_receipt = execute_structured_linked_module_0_3(
                        self.linked, entrypoint, [], self.limits
                    )
                    self.assertEqual(python_receipt, json.loads(process.stdout))


if __name__ == "__main__":
    unittest.main()
