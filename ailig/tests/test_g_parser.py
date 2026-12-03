from __future__ import annotations

import unittest
from pathlib import Path

from ailig.g_parser import GSyntaxError, compile_g, compile_g_bundle, compile_g_with_source_map
from ailig.g_formatter import format_g
from ailig.g_fuzz import generate_programs
from ailig.g_invalid_fuzz import run_campaign as run_invalid_campaign
from ailig.interpreter import execute_module
from ailig.source_map_fuzz import run_campaign as run_source_map_campaign
from ailig.validator import ValidationError, load_json, validate_compilation_bundle, validate_source_map


ROOT = Path(__file__).resolve().parents[1]


class MinimalGParserTests(unittest.TestCase):
    def test_example_compiles_and_executes(self) -> None:
        path = ROOT / "examples" / "pure_choice.ailig"
        module = compile_g(path.read_text(encoding="utf-8"), source_name=path.as_posix())
        result = execute_module(module)
        self.assertEqual("i64", result.result.type)
        self.assertEqual(21, result.result.value)
        self.assertEqual("examples.pure_choice", module["module"])
        canonical = format_g(module)
        self.assertEqual(canonical, format_g(compile_g(canonical)))
        self.assertEqual(result.as_dict()["result"], execute_module(compile_g(canonical)).as_dict()["result"])

    def test_comments_and_blank_lines_are_ignored(self) -> None:
        module = compile_g("ailig 0.1\nmodule tests.comments\nprofile pure\n# note\n\nlet flag:bool = true\nreturn flag\n")
        self.assertIs(True, execute_module(module).result.value)

    def test_python_source_map_is_hash_bound_and_ordered(self) -> None:
        source = "ailig 0.1\nmodule tests.map\nprofile pure\n  let value:i32 = 42\n  return value\n"
        module, source_map = compile_g_with_source_map(source, source_name="python-map.ailig")
        self.assertEqual("ailig.source-map/0.1", source_map["schema"])
        self.assertEqual(["value", "return"], [entry["operation_id"] for entry in source_map["operations"]])
        self.assertEqual(3, source_map["operations"][0]["statement"]["column"])
        self.assertNotIn("expression", source_map["operations"][1])
        self.assertNotIn("source_map", module)
        validate_source_map(source_map, module)
        wrong_hash = dict(source_map, module_sha256="0" * 64)
        with self.assertRaisesRegex(ValidationError, "module hash mismatch"):
            validate_source_map(wrong_hash, module)
        wrong_order = dict(source_map, operations=list(reversed(source_map["operations"])))
        with self.assertRaisesRegex(ValidationError, "IDs/order"):
            validate_source_map(wrong_order, module)

    def test_source_map_mutation_campaign_is_deterministic(self) -> None:
        first = run_source_map_campaign(seed=789, count=40)
        second = run_source_map_campaign(seed=789, count=40)
        self.assertEqual(first, second)
        self.assertTrue(first["passed"])
        self.assertFalse(first["disagreements"])

    def test_compilation_bundle_identity_is_composed(self) -> None:
        source = "ailig 0.1\nmodule tests.bundle\nprofile pure\nlet value:i32 = 42\nreturn value\n"
        bundle = compile_g_bundle(source, source_name="bundle.ailig")
        self.assertEqual("ailig.compilation-bundle/0.1", bundle["schema"])
        self.assertEqual(bundle["manifest"]["module_sha256"], bundle["source_map"]["module_sha256"])
        self.assertEqual(64, len(bundle["bundle_sha256"]))
        validate_source_map(bundle["source_map"], bundle["module"])
        validate_compilation_bundle(bundle)
        altered = dict(bundle, bundle_sha256="0" * 64)
        with self.assertRaisesRegex(ValidationError, "bundle identity mismatch"):
            validate_compilation_bundle(altered)

    def test_existing_cir_formats_and_round_trips_semantically(self) -> None:
        module = load_json(ROOT / "corpus" / "positive" / "pure_add.module.json")
        rebuilt = compile_g(format_g(module))
        self.assertEqual(execute_module(module).as_dict()["result"], execute_module(rebuilt).as_dict()["result"])
        self.assertEqual(format_g(rebuilt), format_g(compile_g(format_g(rebuilt))))

    def test_forward_reference_is_rejected(self) -> None:
        source = "ailig 0.1\nmodule tests.forward\nprofile pure\nlet sum:i64 = arith.add left right\nreturn sum\n"
        with self.assertRaisesRegex(GSyntaxError, "unknown value left") as caught:
            compile_g(source)
        self.assertEqual(
            {
                "schema": "ailig.diagnostic/0.1",
                "phase": "g-parse",
                "code": "unknown_value",
                "line": 4,
                "column": 15,
                "end_column": 35,
                "message": "unknown value left",
            },
            caught.exception.as_dict(),
        )

    def test_property_generator_is_reproducible(self) -> None:
        left = generate_programs(seed=123, count=10)
        right = generate_programs(seed=123, count=10)
        self.assertEqual([program.source for program in left], [program.source for program in right])
        self.assertEqual(10, len(left))

    def test_invalid_mutation_campaign_is_deterministic(self) -> None:
        report = run_invalid_campaign(seed=456, count=100)
        self.assertTrue(report["passed"])
        self.assertEqual(100, sum(report["outcomes"].values()))
        self.assertGreater(report["outcomes"]["diagnostic"], 0)
        self.assertFalse(report["nondeterministic"])
        self.assertFalse(report["rust_nondeterministic"])
        self.assertFalse(report["classification_disagreements"])
        self.assertFalse(report["diagnostic_disagreements"])

    def test_duplicate_and_post_return_statements_are_rejected(self) -> None:
        duplicate = "ailig 0.1\nmodule tests.duplicate\nprofile pure\nlet x:i32 = 1\nlet x:i32 = 2\nreturn x\n"
        with self.assertRaisesRegex(GSyntaxError, "duplicate value x"):
            compile_g(duplicate)
        post_return = "ailig 0.1\nmodule tests.post\nprofile pure\nlet x:i32 = 1\nreturn x\nlet y:i32 = 2\n"
        with self.assertRaisesRegex(GSyntaxError, "statement after return"):
            compile_g(post_return)

    def test_literal_type_and_range_are_checked(self) -> None:
        wrong = "ailig 0.1\nmodule tests.wrong\nprofile pure\nlet flag:bool = 1\nreturn flag\n"
        with self.assertRaisesRegex(GSyntaxError, "literal does not match"):
            compile_g(wrong)
        overflow = f"ailig 0.1\nmodule tests.overflow\nprofile pure\nlet x:i32 = {2**31}\nreturn x\n"
        with self.assertRaisesRegex(GSyntaxError, "outside i32"):
            compile_g(overflow)


if __name__ == "__main__":
    unittest.main()
