from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.cir_executor_0_2 import execute_typed_function_body
from ailig.cir_promotion_0_2 import (
    build_cir_promotion_evaluation,
    validate_cir_promotion_evaluation,
)
from ailig.dual_compilation_bundle_0_2 import validate_dual_compilation_bundle
from ailig.g_parser import (
    compile_g,
    compile_g_0_2,
    compile_g_dual_bundle,
    compile_g_semantic,
)
from ailig.interpreter import execute_module
from ailig.semantic_ir import Literal, Operation, Port, SemanticModule
from ailig.validator import ValidationError


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig-validator.exe" if os.name == "nt" else "ailig-validator")

PROGRAMS = {
    "arithmetic": "ailig 0.1\nmodule tests.arithmetic\nprofile pure\nlet a:i32 = 20\nlet b:i32 = 3\nlet sum:i32 = arith.add a b\nlet difference:i32 = arith.sub sum b\nlet product:i32 = arith.mul difference b\nreturn product\n",
    "equality": "ailig 0.1\nmodule tests.equality\nprofile pure\nlet a:i64 = 20\nlet b:i64 = 22\nlet answer:bool = cmp.eq a b\nreturn answer\n",
    "comparison": "ailig 0.1\nmodule tests.comparison\nprofile pure\nlet a:i64 = 20\nlet b:i64 = 22\nlet answer:bool = cmp.lt a b\nreturn answer\n",
    "selection": "ailig 0.1\nmodule tests.selection\nprofile pure\nlet condition:bool = true\nlet no:i64 = 20\nlet yes:i64 = 22\nlet answer:i64 = value.select condition no yes\nreturn answer\n",
    "dead_code": "ailig 0.1\nmodule tests.dead-code\nprofile pure\nlet unused:i32 = 99\nlet answer:i32 = 42\nreturn answer\n",
}


class SemanticLoweringTests(unittest.TestCase):
    def test_semantic_module_exists_without_any_cir_document(self) -> None:
        module = SemanticModule(
            "tests.semantic-only",
            ("return",),
            (
                Operation(
                    "answer",
                    "const.int",
                    (),
                    (Port("answer", "i32", literal=Literal(42)),),
                ),
                Operation(
                    "return",
                    "result.return",
                    (Port("answer", "i32", source="answer"),),
                    (),
                ),
            ),
        )
        self.assertIs(module, module.validate())

    def test_one_analysis_feeds_both_versions_with_equal_execution(self) -> None:
        for name, source in PROGRAMS.items():
            with self.subTest(name=name):
                semantic = compile_g_semantic(source)
                self.assertEqual(semantic, compile_g_semantic(source))
                legacy = compile_g(source)
                interface, body = compile_g_0_2(source)
                self.assertEqual(semantic.id, legacy["module"])
                self.assertEqual(semantic.id, interface["module"])
                self.assertEqual(
                    execute_module(legacy).as_dict()["result"]["value"],
                    execute_typed_function_body(body, [])["result"]["value"],
                )
                self.assertEqual(
                    execute_module(legacy).as_dict()["trace"],
                    execute_typed_function_body(body, [])["trace"],
                )
                if name == "dead_code":
                    self.assertNotIn(
                        "unused",
                        [operation["id"] for operation in body["operations"]],
                    )
                    _, minimal_body = compile_g_0_2(
                        source.replace("let unused:i32 = 99\n", "")
                    )
                    self.assertEqual(body, minimal_body)

    def test_python_and_rust_emit_byte_equivalent_cir_0_2(self) -> None:
        for name, source in PROGRAMS.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / f"{name}.ailig"
                path.write_text(source, encoding="utf-8")
                remote = json.loads(
                    subprocess.run(
                        [str(RUST_BINARY), "compile-g-0.2", str(path)],
                        check=True,
                        capture_output=True,
                        text=True,
                    ).stdout
                )
                interface, body = compile_g_0_2(source)
                self.assertEqual(interface, remote["interface"])
                self.assertEqual(body, remote["body"])

    def test_dual_bundle_rejects_every_artifact_substitution(self) -> None:
        source = PROGRAMS["selection"]
        bundle = compile_g_dual_bundle(source, source_name="dual.ailig")
        self.assertIs(bundle, validate_dual_compilation_bundle(bundle))
        for field in (
            "legacy_module",
            "typed_interface",
            "typed_body",
            "source_map",
            "manifest",
            "bundle_sha256",
        ):
            with self.subTest(field=field):
                altered = json.loads(json.dumps(bundle))
                if field == "bundle_sha256":
                    altered[field] = "0" * 64
                elif field == "manifest":
                    altered[field]["typed_body_sha256"] = "0" * 64
                else:
                    altered[field]["_tampered"] = True
                with self.assertRaises(ValidationError):
                    validate_dual_compilation_bundle(altered)

    def test_python_and_rust_emit_identical_dual_bundle(self) -> None:
        source = PROGRAMS["selection"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dual.ailig"
            path.write_text(source, encoding="utf-8")
            remote = json.loads(
                subprocess.run(
                    [str(RUST_BINARY), "compile-g-dual", str(path)],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout
            )
            local = compile_g_dual_bundle(source, source_name=str(path))
            self.assertEqual(local, remote)

    def test_current_promotion_baseline_is_honestly_blocked(self) -> None:
        observations = json.loads(
            (ROOT / "evidence" / "cir_promotion_baseline_0_2.json").read_text(
                encoding="utf-8"
            )
        )
        evaluation = build_cir_promotion_evaluation(observations)
        self.assertEqual("blocked", evaluation["decision"])
        self.assertEqual(
            [
                "coverage.seeded_cases",
                "coverage.semantic_cases",
                "project.open_blockers",
            ],
            evaluation["blockers"],
        )
        self.assertIs(evaluation, validate_cir_promotion_evaluation(evaluation))

    def test_python_and_rust_agree_on_promotion_evaluation(self) -> None:
        path = ROOT / "evidence" / "cir_promotion_baseline_0_2.json"
        observations = json.loads(path.read_text(encoding="utf-8"))
        expected = build_cir_promotion_evaluation(observations)
        remote = json.loads(
            subprocess.run(
                [str(RUST_BINARY), "evaluate-cir-promotion", str(path)],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
        )
        self.assertEqual(expected, remote)


if __name__ == "__main__":
    unittest.main()
