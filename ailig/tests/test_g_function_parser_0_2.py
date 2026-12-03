from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.cir_executor_0_2 import execute_typed_function_body
from ailig.g_function_parser_0_2 import compile_g_function_0_2
from ailig.linked_executor_0_2 import execute_linked_module_0_2
from ailig.linked_module_0_2 import build_linked_module_0_2
from ailig.g_parser import GSyntaxError
from ailig.g_function_source_map_0_2 import (
    compile_g_function_with_source_map_0_2,
    validate_g_function_source_map_0_2,
)
from ailig.g_function_transaction_0_2 import (
    build_g_function_transaction_error_0_2,
    compile_link_execute_g_function_0_2,
    run_g_function_transaction_0_2,
    run_g_function_values_0_2,
    validate_g_function_transaction_0_2,
)
from ailig.validator import ValidationError, canonical_hash
from ailig.validator import VALIDATORS
from ailig.project_build_0_1 import execute_project_build_values_0_1
from ailig.g_module_set_0_2 import compile_g_module_set_0_2
from ailig.project_manifest_0_2 import (
    build_project_manifest_0_2,
    validate_project_manifest_0_2,
)
from ailig.project_build_0_2 import (
    build_project_build_0_2,
    execute_project_build_values_0_2,
)
from ailig.project_test_0_1 import build_project_test_case_0_1
from ailig.project_test_0_2 import run_project_tests_0_2, validate_project_test_report_0_2


ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig-validator.exe" if os.name == "nt" else "ailig-validator"
)
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / (
    "ailig.exe" if os.name == "nt" else "ailig"
)


class GFunctionParser02Tests(unittest.TestCase):
    def test_multisource_project_build_is_portable_and_reproducible(self) -> None:
        sources = {
            "src/main.ailig": """ailig 0.2
module app.main
import library.math::add as add
profile pure
export fn main() -> i64
  let left:i64 = 20
  let right:i64 = 22
  let answer:i64 = call add left right
  return answer
end
""",
            "src/math.ailig": """ailig 0.2
module library.math
profile pure
export fn add(left:i64,right:i64) -> i64
  let answer:i64 = arith.add left right
  return answer
end
""",
        }
        manifest = build_project_manifest_0_2(
            name="multicalc", version="1.0.0", sources=sorted(sources),
            entry_module="app.main", entrypoint="main",
        )
        expected = build_project_build_0_2(manifest, sources)
        self.assertEqual(42, execute_project_build_values_0_2(expected, [])["receipt"]["result"]["value"])
        case = build_project_test_case_0_1(
            name="returns_42", arguments=[], expected_value=42
        )
        python_report = run_project_tests_0_2(expected, [case])
        self.assertEqual("passed", python_report["status"])
        validate_project_test_report_0_2(python_report)
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "project"
            for path, source in sources.items():
                target = project / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.encode("utf-8"))
            (project / "ailig-project.json").write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            built = subprocess.run(
                [str(AILIG_BINARY), "build", str(project)],
                check=True, capture_output=True, text=True,
            )
            checked = subprocess.run(
                [str(AILIG_BINARY), "check", str(project)],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual((True, 2), (json.loads(checked.stdout)["valid"], json.loads(checked.stdout)["sources"]))
            run = subprocess.run(
                [str(AILIG_BINARY), "run", str(project), "[]"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(42, json.loads(run.stdout)["value"])
            build_path = project / "build" / "ailig-build.json"
            first_bytes = build_path.read_bytes()
            self.assertEqual(expected, json.loads(first_bytes))
            self.assertEqual(expected["build_sha256"], json.loads(built.stdout)["build_sha256"])
            subprocess.run(
                [str(AILIG_BINARY), "build", str(project)],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(first_bytes, build_path.read_bytes())
            relocated = Path(directory) / "relocated"
            shutil.copytree(project, relocated)
            subprocess.run(
                [str(AILIG_BINARY), "build", str(relocated)],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(first_bytes, (relocated / "build" / "ailig-build.json").read_bytes())
            full = subprocess.run(
                [str(AILIG_BINARY), "execute-project-build-0.2", str(build_path), "[]"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(execute_project_build_values_0_2(expected, []), json.loads(full.stdout))
            shutil.rmtree(project / "src")
            (project / "ailig-project.json").unlink()
            portable = subprocess.run(
                [str(AILIG_BINARY), "exec", str(build_path), "[]"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(42, json.loads(portable.stdout)["value"])
            store = Path(directory) / "store"
            installed = subprocess.run(
                [str(AILIG_BINARY), "install", str(build_path), str(store)],
                check=True, capture_output=True, text=True,
            )
            install_summary = json.loads(installed.stdout)
            installed_exec = subprocess.run(
                [
                    str(AILIG_BINARY), "exec-installed", str(store), "multicalc",
                    install_summary["build_sha256"], "[]",
                ],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(42, json.loads(installed_exec.stdout)["value"])

    def test_multisource_project_manifest_has_python_rust_parity(self) -> None:
        sources = ["src/main.ailig", "src/math.ailig"]
        manifest = build_project_manifest_0_2(
            name="calculator", version="1.2.3-alpha.1+linux",
            sources=sources, entry_module="app.main", entrypoint="main",
        )
        self.assertIs(manifest, validate_project_manifest_0_2(manifest))
        rust = subprocess.run(
            [
                str(RUST_BINARY), "build-project-manifest-0.2", "calculator",
                "1.2.3-alpha.1+linux", json.dumps(sources), "app.main", "main",
            ],
            check=True, capture_output=True, text=True,
        )
        self.assertEqual(manifest, json.loads(rust.stdout))
        for invalid_version in ["01.2.3", "1.02.3", "1.2", "1.2.3-01", "1.2.3+"]:
            with self.assertRaises(ValidationError):
                build_project_manifest_0_2(
                    name="calculator", version=invalid_version, sources=sources,
                    entry_module="app.main",
                )
            invalid = subprocess.run(
                [
                    str(RUST_BINARY), "build-project-manifest-0.2", "calculator",
                    invalid_version, json.dumps(sources), "app.main", "main",
                ],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(2, invalid.returncode)

    def test_module_imports_link_exported_functions_deterministically(self) -> None:
        sources = {
            "src/main.ailig": """ailig 0.2
module app.main
import library.math::add as add
profile pure
export fn main() -> i64
  let left:i64 = 20
  let right:i64 = 22
  let answer:i64 = call add left right
  return answer
end
""",
            "src/math.ailig": """ailig 0.2
module library.math
profile pure
export fn add(left:i64,right:i64) -> i64
  let answer:i64 = arith.add left right
  return answer
end
""",
        }
        interface, bodies, symbols = compile_g_module_set_0_2(
            sources, entry_module="app.main", entrypoint="main"
        )
        self.assertEqual(
            ["app.main::main", "library.math::add"], list(symbols)
        )
        self.assertNotEqual(symbols["app.main::main"], symbols["library.math::add"])
        linked = build_linked_module_0_2(
            interface, bodies, [symbols["app.main::main"]]
        )
        receipt = execute_linked_module_0_2(linked, symbols["app.main::main"], [])
        self.assertEqual(42, receipt["result"]["value"])
        reordered = dict(reversed(list(sources.items())))
        self.assertEqual(
            (interface, bodies, symbols),
            compile_g_module_set_0_2(
                reordered, entry_module="app.main", entrypoint="main"
            ),
        )
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                source_set = Path(directory) / "sources.json"
                source_set.write_text(
                    json.dumps(sources, sort_keys=True), encoding="utf-8"
                )
                rust = subprocess.run(
                    [
                        str(RUST_BINARY), "compile-g-module-set-0.2", str(source_set),
                        "app.main", "main",
                    ],
                    check=True, capture_output=True, text=True,
                )
            self.assertEqual(
                {"interface": interface, "bodies": bodies, "symbols": symbols},
                json.loads(rust.stdout),
            )

    def test_module_imports_reject_private_missing_and_cycles(self) -> None:
        private = """ailig 0.2
module library.private
profile pure
fn hidden() -> i64
  let value:i64 = 1
  return value
end
"""
        consumer = """ailig 0.2
module app.consumer
import library.private::hidden as hidden
profile pure
export fn main() -> i64
  let value:i64 = call hidden
  return value
end
"""
        with self.assertRaisesRegex(ValueError, "is not exported"):
            compile_g_module_set_0_2(
                {"a": consumer, "b": private},
                entry_module="app.consumer", entrypoint="main",
            )
        cycle_a = consumer.replace(
            "library.private::hidden as hidden", "library.private::visible as visible"
        ).replace("call hidden", "call visible")
        cycle_b = """ailig 0.2
module library.private
import app.consumer::main as main
profile pure
export fn visible() -> i64
  let value:i64 = call main
  return value
end
"""
        with self.assertRaisesRegex(ValueError, "import graph must be acyclic"):
            compile_g_module_set_0_2(
                {"a": cycle_a, "b": cycle_b},
                entry_module="app.consumer", entrypoint="main",
            )

    def test_public_new_creates_reproducible_runnable_project(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "My Calculator"
            created = subprocess.run(
                [str(AILIG_BINARY), "new", str(project)],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual("my-calculator", json.loads(created.stdout)["name"])
            manifest = json.loads((project / "ailig-project.json").read_text(encoding="utf-8"))
            self.assertEqual("ailig.project/0.2", manifest["schema"])
            self.assertEqual(["src/answer.ailig", "src/main.ailig"], manifest["sources"])
            self.assertEqual("app.my-calculator", manifest["entry_module"])
            self.assertTrue((project / "src" / "answer.ailig").is_file())
            self.assertTrue((project / "tests" / "returns_42.json").is_file())
            checked = subprocess.run(
                [str(AILIG_BINARY), "check", str(project)],
                check=True, capture_output=True, text=True,
            )
            self.assertTrue(json.loads(checked.stdout)["valid"])
            executed = subprocess.run(
                [str(AILIG_BINARY), "run", str(project), "[]"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(42, json.loads(executed.stdout)["value"])
            tested = subprocess.run(
                [str(AILIG_BINARY), "test", str(project)],
                check=True, capture_output=True, text=True,
            )
            report = json.loads(tested.stdout)
            self.assertEqual("ailig.test-report/0.2", report["schema"])
            validate_project_test_report_0_2(report)
            python_build = build_project_build_0_2(
                manifest,
                {relative: (project / relative).read_text(encoding="utf-8") for relative in manifest["sources"]},
            )
            test_case = json.loads(
                (project / "tests" / "returns_42.json").read_text(encoding="utf-8")
            )
            self.assertEqual(report, run_project_tests_0_2(python_build, [test_case]))
            self.assertEqual(
                ("passed", 1, 1, 0),
                (report["status"], report["total"], report["passed"], report["failed"]),
            )
            source_path = project / "src" / "main.ailig"
            source_path.write_text(
                "# noncanonical\n" + source_path.read_text(encoding="utf-8").replace("  let", "    let"),
                encoding="utf-8",
            )
            answer_path = project / "src" / "answer.ailig"
            answer_path.write_text(
                "# second source\n" + answer_path.read_text(encoding="utf-8").replace("  return", "      return"),
                encoding="utf-8",
            )
            drift = subprocess.run(
                [str(AILIG_BINARY), "fmt", "--check", str(project)],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(1, drift.returncode)
            self.assertTrue(json.loads(drift.stdout)["changed"])
            formatted = subprocess.run(
                [str(AILIG_BINARY), "fmt", str(project)],
                check=True, capture_output=True, text=True,
            )
            self.assertTrue(json.loads(formatted.stdout)["changed"])
            self.assertEqual(2, json.loads(formatted.stdout)["changed_count"])
            stable = subprocess.run(
                [str(AILIG_BINARY), "fmt", "--check", str(project)],
                check=True, capture_output=True, text=True,
            )
            self.assertFalse(json.loads(stable.stdout)["changed"])
            self.assertNotIn("# noncanonical", source_path.read_text(encoding="utf-8"))
            self.assertNotIn("# second source", answer_path.read_text(encoding="utf-8"))
            first_build = subprocess.run(
                [str(AILIG_BINARY), "build", str(project)],
                check=True, capture_output=True, text=True,
            )
            first_summary = json.loads(first_build.stdout)
            first_bytes = (project / "build" / "ailig-build.json").read_bytes()
            second_build = subprocess.run(
                [str(AILIG_BINARY), "build", str(project)],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(first_summary["build_sha256"], json.loads(second_build.stdout)["build_sha256"])
            self.assertEqual(first_bytes, (project / "build" / "ailig-build.json").read_bytes())
            relocated = Path(directory) / "relocated"
            shutil.copytree(project, relocated)
            relocated_build = subprocess.run(
                [str(AILIG_BINARY), "build", str(relocated)],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(first_summary["build_sha256"], json.loads(relocated_build.stdout)["build_sha256"])
            self.assertEqual(first_bytes, (relocated / "build" / "ailig-build.json").read_bytes())
            build_path = relocated / "build" / "ailig-build.json"
            embedded = json.loads(build_path.read_text(encoding="utf-8"))
            shutil.rmtree(relocated / "src")
            (relocated / "ailig-project.json").unlink()
            full = subprocess.run(
                [str(AILIG_BINARY), "execute-project-build-0.2", str(build_path), "[]"],
                check=True, capture_output=True, text=True,
            )
            expected_outcome = execute_project_build_values_0_2(embedded, [])
            self.assertEqual(expected_outcome, json.loads(full.stdout))
            portable = subprocess.run(
                [str(AILIG_BINARY), "exec", str(build_path), "[]"],
                check=True, capture_output=True, text=True,
            )
            portable_summary = json.loads(portable.stdout)
            self.assertEqual(("succeeded", 42), (portable_summary["status"], portable_summary["value"]))
            self.assertEqual(embedded["build_sha256"], portable_summary["build_sha256"])
            store = Path(directory) / "installed"
            installed = subprocess.run(
                [str(AILIG_BINARY), "install", str(build_path), str(store)],
                check=True, capture_output=True, text=True,
            )
            installed_summary = json.loads(installed.stdout)
            self.assertTrue(installed_summary["installed"])
            installed_again = subprocess.run(
                [str(AILIG_BINARY), "install", str(build_path), str(store)],
                check=True, capture_output=True, text=True,
            )
            self.assertFalse(json.loads(installed_again.stdout)["installed"])
            answer_path.write_text(
                answer_path.read_text(encoding="utf-8").replace("= 42", "= 43"),
                encoding="utf-8",
            )
            second = subprocess.run(
                [str(AILIG_BINARY), "build", str(project)],
                check=True, capture_output=True, text=True,
            )
            second_hash = json.loads(second.stdout)["build_sha256"]
            self.assertNotEqual(embedded["build_sha256"], second_hash)
            subprocess.run(
                [str(AILIG_BINARY), "install", str(project), str(store)],
                check=True, capture_output=True, text=True,
            )
            listed = subprocess.run(
                [str(AILIG_BINARY), "installed", str(store)],
                check=True, capture_output=True, text=True,
            )
            installed_builds = json.loads(listed.stdout)["builds"]
            self.assertEqual(2, len(installed_builds))
            self.assertEqual(
                sorted([embedded["build_sha256"], second_hash]),
                [item["build_sha256"] for item in installed_builds],
            )
            installed_exec = subprocess.run(
                [
                    str(AILIG_BINARY), "exec-installed", str(store), "my-calculator",
                    embedded["build_sha256"], "[]",
                ],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(42, json.loads(installed_exec.stdout)["value"])
            pinned = subprocess.run(
                [
                    str(AILIG_BINARY), "pin", str(store), "my-calculator", "stable",
                    embedded["build_sha256"],
                ],
                check=True, capture_output=True, text=True,
            )
            self.assertTrue(json.loads(pinned.stdout)["changed"])
            alias_exec = subprocess.run(
                [str(AILIG_BINARY), "exec-alias", str(store), "my-calculator", "stable", "[]"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(42, json.loads(alias_exec.stdout)["value"])
            redirected = subprocess.run(
                [
                    str(AILIG_BINARY), "pin", str(store), "my-calculator", "stable",
                    second_hash,
                ],
                check=True, capture_output=True, text=True,
            )
            redirect_summary = json.loads(redirected.stdout)
            self.assertEqual(embedded["build_sha256"], redirect_summary["previous_build_sha256"])
            alias_exec = subprocess.run(
                [str(AILIG_BINARY), "exec-alias", str(store), "my-calculator", "stable", "[]"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(43, json.loads(alias_exec.stdout)["value"])
            aliases = subprocess.run(
                [str(AILIG_BINARY), "aliases", str(store), "my-calculator"],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(
                [{"alias": "stable", "build_sha256": second_hash}],
                json.loads(aliases.stdout)["aliases"],
            )
            pinned_removal = subprocess.run(
                [str(AILIG_BINARY), "uninstall", str(store), "my-calculator", second_hash],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(2, pinned_removal.returncode)
            self.assertIn("pinned by alias stable", pinned_removal.stderr)
            subprocess.run(
                [str(AILIG_BINARY), "unpin", str(store), "my-calculator", "stable"],
                check=True, capture_output=True, text=True,
            )
            second_install_root = store / "my-calculator" / second_hash
            unknown_installed_output = second_install_root / "user-output.txt"
            unknown_installed_output.write_text("preserve-installed\n", encoding="utf-8")
            removed = subprocess.run(
                [str(AILIG_BINARY), "uninstall", str(store), "my-calculator", second_hash],
                check=True, capture_output=True, text=True,
            )
            self.assertFalse(json.loads(removed.stdout)["removed_version_directory"])
            self.assertEqual(
                "preserve-installed\n", unknown_installed_output.read_text(encoding="utf-8")
            )
            first_installed_path = Path(installed_summary["path"])
            first_installed_path.write_bytes((project / "build" / "ailig-build.json").read_bytes())
            conflict = subprocess.run(
                [str(AILIG_BINARY), "install", str(build_path), str(store)],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(2, conflict.returncode)
            self.assertIn("conflicts with canonical identity", conflict.stderr)
            preserved = project / "build" / "user-output.txt"
            preserved.write_text("preserve-me\n", encoding="utf-8")
            cleaned = subprocess.run(
                [str(AILIG_BINARY), "clean", str(project)],
                check=True, capture_output=True, text=True,
            )
            clean_summary = json.loads(cleaned.stdout)
            self.assertTrue(clean_summary["cleaned"])
            self.assertTrue(clean_summary["removed"])
            self.assertFalse(clean_summary["removed_build_directory"])
            self.assertFalse((project / "build" / "ailig-build.json").exists())
            self.assertEqual("preserve-me\n", preserved.read_text(encoding="utf-8"))
            cleaned_again = subprocess.run(
                [str(AILIG_BINARY), "clean", str(project)],
                check=True, capture_output=True, text=True,
            )
            self.assertFalse(json.loads(cleaned_again.stdout)["removed"])
            duplicate = subprocess.run(
                [str(AILIG_BINARY), "new", str(project)],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(2, duplicate.returncode)
            self.assertIn("already exists", duplicate.stderr)

    def test_check_command_validates_function_source_without_execution(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        completed = subprocess.run(
            [str(RUST_BINARY), "check-g-functions-0.2", "examples/calculator_add.ailig"],
            check=True, capture_output=True, text=True, cwd=ROOT,
        )
        summary = json.loads(completed.stdout)
        self.assertEqual(
            {
                "valid": True,
                "module": "examples.calculator-add",
                "profile": "pure",
                "functions": 1,
                "exports": ["main"],
            },
            {key: summary[key] for key in ("valid", "module", "profile", "functions", "exports")},
        )
        for key in ("module_sha256", "source_sha256", "source_map_sha256"):
            self.assertRegex(summary[key], r"^[0-9a-f]{64}$")
        public_check = subprocess.run(
            [str(AILIG_BINARY), "check", "examples/calculator_add.ailig"],
            check=True, capture_output=True, text=True, cwd=ROOT,
        )
        self.assertEqual(summary, json.loads(public_check.stdout))
        public_run = subprocess.run(
            [str(AILIG_BINARY), "run", "examples/calculator_add.ailig", "[20,22]"],
            check=True, capture_output=True, text=True, cwd=ROOT,
        )
        run_summary = json.loads(public_run.stdout)
        self.assertEqual("succeeded", run_summary["status"])
        self.assertEqual(42, run_summary["value"])
        with tempfile.TemporaryDirectory() as directory:
            invalid = Path(directory) / "invalid.ailig"
            invalid.write_text("ailig broken\n", encoding="utf-8")
            rejected = subprocess.run(
                [str(RUST_BINARY), "check-g-functions-0.2", str(invalid)],
                check=False, capture_output=True, text=True,
            )
        self.assertEqual(2, rejected.returncode)
        diagnostic = json.loads(rejected.stderr)
        self.assertEqual("ailig.diagnostic/0.1", diagnostic["schema"])
        self.assertEqual("g-parse", diagnostic["phase"])

    def test_scalar_value_cli_derives_typed_arguments_with_parity(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        source_name = "examples/calculator_add.ailig"
        source_path = ROOT / source_name
        source = source_path.read_text(encoding="utf-8")
        cases = [
            ([20, 22], "succeeded", "804db01501ea9a05b2cbd1c83a8c099407b9ffbfb7ea1b3ce46b5023626dd609"),
            ([2**63 - 1, 1], "failed", "6bf947d44f1210a8d9c5c6098b09a531eb53ca3fccc6ea7121a766417351737d"),
            ([20], "failed", "14435bfabcd0e286f2d16d1bb0bdac6d91e1900775cadfbdc15935f9c39df5d8"),
            ([True, 22], "failed", "6d7d315fd22ca665416866c455bd3a9365e18fb128fa64dd3c9e0baf418566e1"),
            ([20, 22, 23], "failed", "59a362294723fb609580de1c307d72ba6bfd5ed79d5a495aed714343602fe455"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            values_path = Path(directory) / "values.json"
            for values, outcome_status, result_sha256 in cases:
                expected = run_g_function_values_0_2(
                    source, source_name=source_name, entrypoint="main", values=values
                )
                values_path.write_text(json.dumps(values), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY), "run-g-function-values-0.2", source_name,
                        "main", str(values_path),
                    ],
                    check=True, capture_output=True, text=True, cwd=ROOT,
                )
                self.assertEqual(expected, json.loads(completed.stdout))
                inline = subprocess.run(
                    [
                        str(RUST_BINARY), "run-g-function-values-0.2", source_name,
                        "main", json.dumps(values, separators=(",", ":")),
                    ],
                    check=True, capture_output=True, text=True, cwd=ROOT,
                )
                self.assertEqual(expected, json.loads(inline.stdout))
                summary = subprocess.run(
                    [
                        str(RUST_BINARY), "eval-g-function-values-0.2", source_name,
                        "main", json.dumps(values, separators=(",", ":")),
                    ],
                    check=True, capture_output=True, text=True, cwd=ROOT,
                )
                summary_value = json.loads(summary.stdout)
                self.assertEqual(expected["result_sha256"], summary_value["result_sha256"])
                self.assertEqual(
                    expected["transaction"]["transaction_sha256"],
                    summary_value["transaction_sha256"],
                )
                self.assertEqual(outcome_status, summary_value["status"])
                if outcome_status == "succeeded":
                    self.assertEqual(42, summary_value["value"])
                    self.assertIn("type_sha256", summary_value)
                else:
                    self.assertEqual(
                        expected["transaction"]["outcome"]["failure"],
                        summary_value["failure"],
                    )
                self.assertEqual("succeeded", expected["status"])
                self.assertEqual(outcome_status, expected["transaction"]["outcome"]["status"])
                self.assertEqual(result_sha256, expected["result_sha256"])

    def test_seeded_total_transaction_campaign_has_runtime_parity(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        template = (
            "ailig 0.2\nmodule generated.total-{case:02d}\nprofile pure\n"
            "export fn main(left:i64, right:i64) -> i64\n"
            "  let answer:i64 = arith.add left right\n  return answer\nend\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "generated.ailig"
            arguments_path = Path(directory) / "arguments.json"
            for case in range(48):
                source = template.format(case=case)
                _, bodies = compile_g_function_0_2(source)
                arguments = [
                    {"name": item["name"], "type_sha256": item["type_sha256"], "value": value}
                    for item, value in zip(bodies["main"]["parameters"], [case, case + 1], strict=True)
                ]
                family = case % 3
                if family == 1:
                    source = source.replace("ailig 0.2", "ailig broken")
                elif family == 2:
                    arguments[0]["name"] = "wrong"
                source_path.write_bytes(source.encode("utf-8"))
                arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
                expected = run_g_function_transaction_0_2(
                    source, source_name=source_path.as_posix(), entrypoint="main",
                    arguments=arguments,
                )
                completed = subprocess.run(
                    [
                        str(RUST_BINARY), "run-g-functions-total-0.2", str(source_path),
                        "main", str(arguments_path),
                    ],
                    check=True, capture_output=True, text=True,
                )
                self.assertEqual(expected, json.loads(completed.stdout), msg=f"case {case}")
                if family == 1:
                    self.assertEqual("failed", expected["status"])
                else:
                    self.assertEqual("succeeded", expected["status"])
                    self.assertEqual(
                        "failed" if family == 2 else "succeeded",
                        expected["transaction"]["outcome"]["status"],
                    )
                self.assertIs(expected, VALIDATORS["g-function-transaction-result"](expected))

    def test_python_and_rust_transaction_error_envelopes_are_identical(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        source_path = ROOT / "examples" / "calculator_add.ailig"
        valid_source = source_path.read_text(encoding="utf-8")
        _, bodies = compile_g_function_0_2(valid_source)
        arguments = [
            {"name": item["name"], "type_sha256": item["type_sha256"], "value": value}
            for item, value in zip(bodies["main"]["parameters"], [20, 22], strict=True)
        ]
        cases = [
            (valid_source.replace("ailig 0.2", "ailig invalid"), "main"),
            (valid_source, "missing"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            generated = Path(directory) / "generated.ailig"
            arguments_path = Path(directory) / "arguments.json"
            arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
            for source, entrypoint in cases:
                generated.write_bytes(source.encode("utf-8"))
                try:
                    compile_link_execute_g_function_0_2(
                        source,
                        source_name=generated.as_posix(),
                        entrypoint=entrypoint,
                        arguments=arguments,
                    )
                except Exception as error:
                    expected = build_g_function_transaction_error_0_2(error)
                else:
                    self.fail("invalid transaction unexpectedly succeeded")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY), "run-g-functions-0.2", str(generated),
                        entrypoint, str(arguments_path),
                    ],
                    check=False, capture_output=True, text=True,
                )
                self.assertEqual(2, completed.returncode)
                self.assertEqual(expected, json.loads(completed.stderr))
                self.assertIs(
                    expected,
                    VALIDATORS["g-function-transaction-error"](expected),
                )

    def test_python_and_rust_function_transactions_are_identical(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        source_path = ROOT / "examples" / "calculator_module.ailig"
        source = source_path.read_text(encoding="utf-8")
        _, bodies = compile_g_function_0_2(source)
        arguments = [
            {
                "name": parameter["name"],
                "type_sha256": parameter["type_sha256"],
                "value": value,
            }
            for parameter, value in zip(
                bodies["main"]["parameters"], [20, 22], strict=True
            )
        ]
        expected = compile_link_execute_g_function_0_2(
            source,
            source_name=source_path.as_posix(),
            entrypoint="main",
            arguments=arguments,
        )
        with tempfile.TemporaryDirectory() as directory:
            arguments_path = Path(directory) / "arguments.json"
            arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
            completed = subprocess.run(
                [
                    str(RUST_BINARY), "run-g-functions-0.2", str(source_path),
                    "main", str(arguments_path),
                ],
                check=True, capture_output=True, text=True,
            )
        self.assertEqual(expected, json.loads(completed.stdout))
        self.assertEqual("succeeded", expected["outcome"]["status"])
        self.assertEqual(42, expected["outcome"]["receipt"]["result"]["value"])
        validate_g_function_transaction_0_2(expected)
        self.assertIs(expected, VALIDATORS["g-function-transaction"](expected))

    def test_function_transaction_rejects_tampering_and_matches_failures(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        source_path = ROOT / "examples" / "calculator_add.ailig"
        source = source_path.read_text(encoding="utf-8")
        _, bodies = compile_g_function_0_2(source)
        parameters = bodies["main"]["parameters"]
        base = [
            {"name": item["name"], "type_sha256": item["type_sha256"], "value": value}
            for item, value in zip(parameters, [20, 22], strict=True)
        ]
        valid = compile_link_execute_g_function_0_2(
            source, source_name=source_path.as_posix(), entrypoint="main", arguments=base
        )
        for path in (
            ("source_map", "module_sha256"),
            ("linked", "linked_sha256"),
            ("requirements", "linked_sha256"),
            ("limits", "limits_sha256"),
            ("outcome", "outcome_sha256"),
        ):
            altered = json.loads(json.dumps(valid))
            altered[path[0]][path[1]] = "0" * 64
            with self.assertRaises(ValidationError, msg=".".join(path)):
                validate_g_function_transaction_0_2(altered)
        failures = [
            [{**base[0], "name": "wrong"}, base[1]],
            [{**base[0], "value": 2**63 - 1}, {**base[1], "value": 1}],
        ]
        expected_codes = ["invalid_arguments", "arithmetic_overflow"]
        with tempfile.TemporaryDirectory() as directory:
            arguments_path = Path(directory) / "arguments.json"
            for arguments, code in zip(failures, expected_codes, strict=True):
                expected = compile_link_execute_g_function_0_2(
                    source,
                    source_name=source_path.as_posix(),
                    entrypoint="main",
                    arguments=arguments,
                )
                arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY), "run-g-functions-0.2", str(source_path),
                        "main", str(arguments_path),
                    ],
                    check=True, capture_output=True, text=True,
                )
                self.assertEqual(expected, json.loads(completed.stdout))
                self.assertEqual("failed", expected["outcome"]["status"])
                self.assertEqual(code, expected["outcome"]["failure"]["code"])

    def test_invalid_python_rust_function_diagnostics_match(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        valid = (
            "ailig 0.2\nmodule tests.invalid\nprofile pure\n"
            "export fn main(left:i64, right:i64) -> i64\n"
            "  let answer:i64 = arith.add left right\n"
            "  return answer\nend\n"
        )
        invalid_sources = [
            valid.replace("ailig 0.2", "ailig 0.1"),
            valid.replace("module tests.invalid", "mod tests.invalid"),
            valid.replace("module tests.invalid", "module Tests.invalid"),
            valid.replace("profile pure", "profile systems"),
            valid.replace("export fn main", "export function main"),
            valid.removesuffix("end\n"),
            valid.replace("left:i64, right:i64", "right:i64, left:i64"),
            valid.replace(
                "  let answer:i64 = arith.add left right",
                "  let answer = arith.add left right",
            ),
            valid.replace(
                "  return answer",
                "  let answer:i64 = arith.add left right\n  return answer",
            ),
            valid.replace("arith.add left right", "true"),
            valid.replace("arith.add left right", str(2**80)),
            valid.replace("arith.add left right", "call missing left right"),
            valid.replace("arith.add left right", "arith.add left"),
            valid.replace("arith.add left right", "arith.add left missing"),
            valid.replace("return answer", "return missing"),
            valid.replace(" -> i64", " -> bool"),
            valid.replace("  return answer\n", ""),
        ]
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "invalid.ailig"
            for case, source in enumerate(invalid_sources):
                try:
                    compile_g_function_0_2(source)
                except GSyntaxError as error:
                    expected = error.as_dict()
                else:
                    self.fail(f"Python accepted invalid generated case {case}")
                source_path.write_text(source, encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY), "compile-g-functions-0.2",
                        str(source_path),
                    ],
                    check=False, capture_output=True, text=True,
                )
                self.assertEqual(2, completed.returncode, msg=f"case {case}")
                self.assertEqual(
                    expected,
                    json.loads(completed.stderr),
                    msg=f"diagnostic divergence in invalid case {case}",
                )

    def test_seeded_python_rust_function_frontend_campaign(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        generator = random.Random(0xA11F0202)
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "generated.ailig"
            for case in range(64):
                left = generator.randint(-(2**30), 2**30)
                right = generator.randint(-(2**30), 2**30)
                family = case % 4
                if family == 0:
                    expression, result = (
                        f"arith.{generator.choice(['add', 'sub', 'mul'])} left right",
                        "i64",
                    )
                elif family == 1:
                    expression, result = (
                        f"cmp.{generator.choice(['eq', 'lt'])} left right",
                        "bool",
                    )
                elif family == 2:
                    expression, result = "value.select condition left right", "i64"
                else:
                    expression, result = "call helper left right", "i64"
                helper = ""
                if family == 3:
                    helper = (
                        "fn helper(left:i64, right:i64) -> i64\n"
                        "  let answer:i64 = arith.add left right\n"
                        "  return answer\nend\n"
                    )
                condition = ""
                if family == 2:
                    condition = "  let condition:bool = cmp.lt left right\n"
                source = (
                    f"ailig 0.2\nmodule generated.case-{case:02d}\nprofile pure\n"
                    f"{helper}export fn main() -> {result}\n"
                    f"  let left:i64 = {left}\n  let right:i64 = {right}\n"
                    f"{condition}  let answer:{result} = {expression}\n"
                    "  return answer\nend\n"
                )
                source_path.write_bytes(source.encode("utf-8"))
                interface, bodies, source_map = (
                    compile_g_function_with_source_map_0_2(
                        source, source_name=source_path.as_posix()
                    )
                )
                completed = subprocess.run(
                    [
                        str(RUST_BINARY),
                        "compile-g-functions-source-map-0.2",
                        str(source_path),
                    ],
                    check=True, capture_output=True, text=True,
                )
                self.assertEqual(
                    {
                        "interface": interface,
                        "bodies": bodies,
                        "source_map": source_map,
                    },
                    json.loads(completed.stdout),
                    msg=f"frontend divergence in generated case {case}",
                )

    def test_python_and_rust_frontends_emit_identical_cir(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        for name in ("calculator_add.ailig", "calculator_module.ailig"):
            source_path = ROOT / "examples" / name
            interface, bodies = compile_g_function_0_2(
                source_path.read_text(encoding="utf-8")
            )
            completed = subprocess.run(
                [str(RUST_BINARY), "compile-g-functions-0.2", str(source_path)],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(
                {"interface": interface, "bodies": bodies},
                json.loads(completed.stdout),
            )

    def test_calculator_accepts_runtime_arguments(self) -> None:
        source = (ROOT / "examples" / "calculator_add.ailig").read_text(
            encoding="utf-8"
        )
        interface, bodies = compile_g_function_0_2(source)
        body = bodies["main"]
        identities = {
            parameter["name"]: parameter["type_sha256"]
            for parameter in body["parameters"]
        }
        arguments = [
            {"name": "left", "type_sha256": identities["left"], "value": 19},
            {"name": "right", "type_sha256": identities["right"], "value": 23},
        ]
        receipt = execute_typed_function_body(body, arguments)
        self.assertEqual(42, receipt["result"]["value"])
        self.assertEqual("examples.calculator-add", interface["module"])
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                body_path = Path(directory) / "body.json"
                arguments_path = Path(directory) / "arguments.json"
                body_path.write_text(json.dumps(body), encoding="utf-8")
                arguments_path.write_text(json.dumps(arguments), encoding="utf-8")
                completed = subprocess.run(
                    [
                        str(RUST_BINARY), "execute-typed-function-body",
                        str(body_path), str(arguments_path),
                    ],
                    check=True, capture_output=True, text=True,
                )
            self.assertEqual(receipt, json.loads(completed.stdout))

    def test_parameters_are_canonical_and_return_is_typed(self) -> None:
        unsorted = """ailig 0.2
module tests.bad
profile pure
export fn main(z:i64, a:i64) -> i64
return z
end
"""
        with self.assertRaisesRegex(GSyntaxError, "unique and sorted"):
            compile_g_function_0_2(unsorted)
        wrong_return = """ailig 0.2
module tests.bad-return
profile pure
export fn main(value:i64) -> bool
return value
end
"""
        with self.assertRaisesRegex(GSyntaxError, "return type"):
            compile_g_function_0_2(wrong_return)

    def test_multiple_functions_and_pure_call_execute(self) -> None:
        source = (ROOT / "examples" / "calculator_module.ailig").read_text(
            encoding="utf-8"
        )
        interface, bodies = compile_g_function_0_2(source)
        linked = build_linked_module_0_2(interface, bodies)
        parameters = bodies["main"]["parameters"]
        arguments = [
            {
                "name": parameter["name"],
                "type_sha256": parameter["type_sha256"],
                "value": value,
            }
            for parameter, value in zip(parameters, [20, 22], strict=True)
        ]
        receipt = execute_linked_module_0_2(linked, "main", arguments)
        self.assertEqual(42, receipt["result"]["value"])
        self.assertEqual(["main.answer", "add.answer", "add.return", "main.return"], receipt["trace"])

    def test_rejects_unknown_callee_and_call_type_mismatch(self) -> None:
        unknown = """ailig 0.2
module tests.unknown-call
profile pure
export fn main(value:i64) -> i64
let answer:i64 = call missing value
return answer
end
"""
        with self.assertRaisesRegex(GSyntaxError, "unknown call target"):
            compile_g_function_0_2(unknown)
        mismatch = """ailig 0.2
module tests.call-type
profile pure
fn helper(value:i32) -> i32
return value
end
export fn main(value:i64) -> i32
let answer:i32 = call helper value
return answer
end
"""
        with self.assertRaisesRegex(GSyntaxError, "differs"):
            compile_g_function_0_2(mismatch)

    def test_rejects_recursive_or_noncanonical_function_graph(self) -> None:
        recursive = """ailig 0.2
module tests.recursive
profile pure
fn left(value:i64) -> i64
let answer:i64 = call right value
return answer
end
export fn right(value:i64) -> i64
let answer:i64 = call left value
return answer
end
"""
        with self.assertRaisesRegex(GSyntaxError, "acyclic"):
            compile_g_function_0_2(recursive)
        unsorted = recursive.replace("fn left", "fn zleft").replace(
            "call left", "call zleft"
        )
        with self.assertRaisesRegex(GSyntaxError, "functions must be sorted"):
            compile_g_function_0_2(unsorted)

    def test_function_source_map_binds_every_body_and_operation(self) -> None:
        source = (ROOT / "examples" / "calculator_module.ailig").read_text(
            encoding="utf-8"
        )
        interface, bodies, source_map = compile_g_function_with_source_map_0_2(
            source, source_name="calculator_module.ailig"
        )
        self.assertEqual(
            ["add", "main"],
            [item["function"] for item in source_map["functions"]],
        )
        self.assertEqual(
            [["answer", "return"], ["answer", "return"]],
            [
                [operation["operation_id"] for operation in item["operations"]]
                for item in source_map["functions"]
            ],
        )
        self.assertEqual(
            interface["module_sha256"], source_map["module_sha256"]
        )
        validate_g_function_source_map_0_2(
            source_map, interface=interface, bodies=bodies, source=source
        )

    def test_python_and_rust_emit_identical_function_source_maps(self) -> None:
        if not RUST_BINARY.exists():
            self.skipTest("Rust validator binary is not built")
        for name in ("calculator_add.ailig", "calculator_module.ailig"):
            source_path = ROOT / "examples" / name
            source = source_path.read_text(encoding="utf-8")
            interface, bodies, source_map = (
                compile_g_function_with_source_map_0_2(
                    source, source_name=source_path.as_posix()
                )
            )
            completed = subprocess.run(
                [
                    str(RUST_BINARY),
                    "compile-g-functions-source-map-0.2",
                    str(source_path),
                ],
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(
                {
                    "interface": interface,
                    "bodies": bodies,
                    "source_map": source_map,
                },
                json.loads(completed.stdout),
            )

    def test_function_source_map_rejects_source_or_body_substitution(self) -> None:
        source = (ROOT / "examples" / "calculator_module.ailig").read_text(
            encoding="utf-8"
        )
        interface, bodies, source_map = compile_g_function_with_source_map_0_2(
            source
        )
        with self.assertRaisesRegex(ValidationError, "source bytes"):
            validate_g_function_source_map_0_2(
                source_map,
                interface=interface,
                bodies=bodies,
                source=source + "\n",
            )
        altered = json.loads(json.dumps(source_map))
        altered["functions"][0]["body_sha256"] = "0" * 64
        altered["source_map_sha256"] = canonical_hash({
            key: member for key, member in altered.items()
            if key != "source_map_sha256"
        })
        with self.assertRaisesRegex(ValidationError, "differs from body"):
            validate_g_function_source_map_0_2(
                altered, interface=interface, bodies=bodies, source=source
            )


if __name__ == "__main__":
    unittest.main()
