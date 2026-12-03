from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.bounded_execution_outcome_0_3 import execute_typed_function_body_outcome_0_3
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError, compile_g_bounded_0_3, format_g_bounded_0_3

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")

CONCAT = '''ailig 0.3
module text.demo
profile pure
export fn main(left:string<8>, right:string<8>) -> string<16>
  let joined:string<16> = string.concat left right
  return joined
end
'''


class BoundedGParser03Tests(unittest.TestCase):
    def test_compiled_program_executes_through_total_outcome(self) -> None:
        interface, bodies = compile_g_bounded_0_3(CONCAT)
        self.assertEqual("ailig.typed-module-interface/0.3", interface["schema"])
        outcome = execute_typed_function_body_outcome_0_3(bodies["main"], ["olá", " mundo"], max_live_capacity_bytes=32)
        self.assertEqual("olá mundo", outcome["receipt"]["result"]["value"])

    def test_string_literal_is_json_and_formatter_is_idempotent(self) -> None:
        source = 'ailig 0.3\nmodule text.literal\nprofile pure\nexport fn main() -> string<16>\nlet value:string<16> = "ol\\u00e1"\nreturn value\nend\n'
        formatted = format_g_bounded_0_3(source)
        self.assertIn('  let value:string<16> = "olá"', formatted)
        self.assertEqual(formatted, format_g_bounded_0_3(formatted))

    def test_bytes_literal_uses_canonical_base64url(self) -> None:
        source = 'ailig 0.3\nmodule bytes.literal\nprofile pure\nexport fn main() -> bytes<8>\nlet value:bytes<8> = bytes"AAH_"\nreturn value\nend\n'
        _, bodies = compile_g_bounded_0_3(source)
        outcome = execute_typed_function_body_outcome_0_3(bodies["main"], [], max_live_capacity_bytes=8)
        self.assertEqual({"bytes": "AAH_"}, outcome["receipt"]["result"]["value"])

    def test_length_and_equality_types_are_checked_by_cir(self) -> None:
        source = 'ailig 0.3\nmodule text.length\nprofile pure\nexport fn main(value:string<8>) -> u64\nlet length:u64 = string.byte-length value\nreturn length\nend\n'
        _, bodies = compile_g_bounded_0_3(source)
        outcome = execute_typed_function_body_outcome_0_3(bodies["main"], ["olá"], max_live_capacity_bytes=16)
        self.assertEqual(4, outcome["receipt"]["result"]["value"])

    def test_capacity_over_one_mib_is_rejected(self) -> None:
        with self.assertRaisesRegex(BoundedSyntaxError, "capacity_out_of_range"):
            compile_g_bounded_0_3(CONCAT.replace("string<16>", "string<1048577>"))

    def test_parameters_must_be_canonical(self) -> None:
        with self.assertRaisesRegex(BoundedSyntaxError, "noncanonical_parameters"):
            compile_g_bounded_0_3(CONCAT.replace("left:string<8>, right:string<8>", "right:string<8>, left:string<8>"))

    def test_invalid_semantics_becomes_structured_diagnostic(self) -> None:
        source = CONCAT.replace("let joined:string<16>", "let joined:string<8>")
        with self.assertRaisesRegex(BoundedSyntaxError, "return_type_mismatch"):
            compile_g_bounded_0_3(source)

    def test_python_and_rust_compilers_and_formatters_are_identical(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "main.ailig"; path.write_text(CONCAT, encoding="utf-8")
            interface, bodies = compile_g_bounded_0_3(CONCAT)
            compiled = subprocess.run([str(AILIG_BINARY), "compile-g-bounded-0.3", str(path)], capture_output=True, text=True)
            formatted = subprocess.run([str(AILIG_BINARY), "format-g-bounded-0.3", str(path)], capture_output=True, text=True)
            self.assertEqual(0, compiled.returncode, compiled.stderr)
            self.assertEqual({"interface": interface, "bodies": bodies}, json.loads(compiled.stdout))
            self.assertEqual(format_g_bounded_0_3(CONCAT), formatted.stdout)


if __name__ == "__main__":
    unittest.main()
