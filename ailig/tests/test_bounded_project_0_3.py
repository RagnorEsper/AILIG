from __future__ import annotations
import unittest
import json
import os
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path
from ailig.bounded_project_0_3 import build_bounded_project_manifest_0_3, build_bounded_project_0_3, build_bounded_test_case_0_3, execute_bounded_project_0_3, run_bounded_project_tests_0_3, validate_bounded_project_build_0_3, validate_bounded_project_manifest_0_3
from ailig.tests.test_g_bounded_parser_0_3 import CONCAT
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")

class BoundedProject03Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.project = build_bounded_project_manifest_0_3(name="text-demo", version="1.0.0", source="src/main.ailig", entrypoint="main", max_live_capacity_bytes=32)
        self.build = build_bounded_project_0_3(self.project, CONCAT)
    def test_manifest_and_build_are_reproducible(self) -> None:
        self.assertEqual(self.project, build_bounded_project_manifest_0_3(name="text-demo", version="1.0.0", source="src/main.ailig", entrypoint="main", max_live_capacity_bytes=32))
        self.assertEqual(self.build, build_bounded_project_0_3(self.project, CONCAT)); validate_bounded_project_manifest_0_3(self.project); validate_bounded_project_build_0_3(self.build)
    def test_build_executes_without_recompiling_at_call_site(self) -> None:
        outcome = execute_bounded_project_0_3(self.build, ["olá", " mundo"])
        self.assertEqual("olá mundo", outcome["receipt"]["result"]["value"])
    def test_test_report_is_hash_bound_and_total(self) -> None:
        tests = [build_bounded_test_case_0_3("ascii", ["a", "b"], "ab"), build_bounded_test_case_0_3("unicode", ["olá", " mundo"], "olá mundo")]
        report = run_bounded_project_tests_0_3(self.build, tests)
        self.assertEqual(("passed", 2, 0), (report["status"], report["passed"], report["failed"]))
    def test_failure_is_reported_not_raised(self) -> None:
        report = run_bounded_project_tests_0_3(self.build, [build_bounded_test_case_0_3("wrong", ["a", "b"], "other")])
        self.assertEqual("failed", report["status"])
    def test_tampering_and_unsafe_manifest_fail_closed(self) -> None:
        changed = deepcopy(self.build); changed["source"]["text"] += "\n"
        with self.assertRaises(ValidationError): validate_bounded_project_build_0_3(changed)
        with self.assertRaises(ValidationError): build_bounded_project_manifest_0_3(name="bad", version="1.0.0", source="../bad.ailig", max_live_capacity_bytes=32)
    def test_python_and_rust_build_and_report_are_identical(self) -> None:
        if not AILIG_BINARY.exists(): self.skipTest("AILIG binary is not built")
        tests = [build_bounded_test_case_0_3("ascii", ["a", "b"], "ab"), build_bounded_test_case_0_3("wrong", ["a", "b"], "other")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); project_path = root / "project.json"; source_path = root / "main.ailig"; build_path = root / "build.json"; tests_path = root / "tests.json"
            project_path.write_text(json.dumps(self.project, ensure_ascii=False), encoding="utf-8"); source_path.write_text(CONCAT, encoding="utf-8", newline="")
            built = subprocess.run([str(AILIG_BINARY), "build-bounded-project-0.3", str(project_path), str(source_path)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(0, built.returncode, built.stderr); self.assertEqual(self.build, json.loads(built.stdout))
            build_path.write_text(json.dumps(self.build, ensure_ascii=False), encoding="utf-8"); tests_path.write_text(json.dumps(tests, ensure_ascii=False), encoding="utf-8")
            tested = subprocess.run([str(AILIG_BINARY), "test-bounded-project-0.3", str(build_path), str(tests_path)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(0, tested.returncode, tested.stderr); self.assertEqual(run_bounded_project_tests_0_3(self.build, tests), json.loads(tested.stdout))

if __name__ == "__main__": unittest.main()
