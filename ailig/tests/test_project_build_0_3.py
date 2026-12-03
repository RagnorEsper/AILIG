from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.project_build_0_2 import build_project_build_0_2
from ailig.project_build_0_3 import build_project_build_0_3, execute_project_build_values_0_3, validate_project_build_0_3
from ailig.project_lock_0_1 import build_project_lock_0_1
from ailig.project_manifest_0_2 import build_project_manifest_0_2
from ailig.project_manifest_0_3 import build_project_manifest_0_3
from ailig.project_test_0_1 import build_project_test_case_0_1
from ailig.project_test_0_2 import run_project_tests_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")


def library(version: str = "1.2.0") -> dict:
    sources = {"src/answer.ailig": """ailig 0.2
module math.api
profile pure
export fn answer() -> i64
  let value:i64 = 42
  return value
end
"""}
    project = build_project_manifest_0_2(name="math", version=version, sources=sorted(sources), entry_module="math.api", entrypoint="answer")
    return build_project_build_0_2(project, sources)


class ProjectBuild03Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.sources = {"src/main.ailig": """ailig 0.2
module application.main
import math.api::answer as answer
profile pure
export fn main() -> i64
  let value:i64 = call answer
  return value
end
"""}
        self.project = build_project_manifest_0_3(
            name="application", version="1.0.0", sources=sorted(self.sources),
            entry_module="application.main", dependencies=[{"name": "math", "requirement": "^1.0.0"}],
        )
        self.dependency = library()
        self.lock = build_project_lock_0_1(self.project, [self.dependency])

    def test_locked_dependency_import_executes_and_build_is_self_contained(self) -> None:
        build = build_project_build_0_3(self.project, self.lock, self.sources, [self.dependency])
        self.assertEqual(42, execute_project_build_values_0_3(build, [])["receipt"]["result"]["value"])
        self.assertEqual(2, len(build["source_map"]["sources"]))
        self.assertEqual("deps/math/src/answer.ailig", build["source_map"]["sources"][0]["path"])
        validate_project_build_0_3(build)

    def test_wrong_dependency_and_reserved_path_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "differs from lock"):
            build_project_build_0_3(self.project, self.lock, self.sources, [library("1.3.0")])
        with self.assertRaisesRegex(ValidationError, "reserved"):
            build_project_build_0_3(self.project, self.lock, {"deps/math/src/main.ailig": self.sources["src/main.ailig"]}, [self.dependency])

    def test_tampered_embedded_dependency_is_rejected(self) -> None:
        build = build_project_build_0_3(self.project, self.lock, self.sources, [self.dependency])
        build["dependencies"][0]["sources"][0]["text"] += "# tamper\n"
        with self.assertRaises(ValidationError):
            validate_project_build_0_3(build)

    def test_public_build_is_python_identical_and_portable_without_store(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        expected = build_project_build_0_3(self.project, self.lock, self.sources, [self.dependency])
        with tempfile.TemporaryDirectory() as directory:
            root, store = Path(directory) / "application", Path(directory) / "store"
            (root / "src").mkdir(parents=True)
            (root / "src/main.ailig").write_bytes(self.sources["src/main.ailig"].encode("utf-8"))
            (root / "ailig-project.json").write_text(json.dumps(self.project), encoding="utf-8")
            (root / "ailig-lock.json").write_text(json.dumps(self.lock), encoding="utf-8")
            (root / "tests").mkdir()
            test_case = build_project_test_case_0_1(
                name="returns_42", arguments=[], expected_value=42
            )
            (root / "tests/returns_42.json").write_text(json.dumps(test_case), encoding="utf-8")
            dependency_path = Path(directory) / "dependency.json"
            dependency_path.write_text(json.dumps(self.dependency), encoding="utf-8")
            subprocess.run([str(AILIG_BINARY), "install", str(dependency_path), str(store)], check=True, capture_output=True, text=True)
            summary = subprocess.run([str(AILIG_BINARY), "build", str(root), "--store", str(store)], check=True, capture_output=True, text=True)
            self.assertEqual(expected["build_sha256"], json.loads(summary.stdout)["build_sha256"])
            build_path = root / "build/ailig-build.json"
            self.assertEqual(expected, json.loads(build_path.read_text(encoding="utf-8")))
            checked = subprocess.run([str(AILIG_BINARY), "check", str(root), "--store", str(store)], check=True, capture_output=True, text=True)
            self.assertEqual((True, 1), (json.loads(checked.stdout)["valid"], json.loads(checked.stdout)["dependencies"]))
            run = subprocess.run([str(AILIG_BINARY), "run", str(root), "[]", "--store", str(store)], check=True, capture_output=True, text=True)
            self.assertEqual(42, json.loads(run.stdout)["value"])
            tested = subprocess.run([str(AILIG_BINARY), "test", str(root), "--store", str(store)], check=True, capture_output=True, text=True)
            self.assertEqual(run_project_tests_0_3(expected, [test_case]), json.loads(tested.stdout))
            shutil.rmtree(root / "src")
            (root / "ailig-project.json").unlink(); (root / "ailig-lock.json").unlink()
            shutil.rmtree(store)
            executed = subprocess.run([str(AILIG_BINARY), "exec", str(build_path), "[]"], check=True, capture_output=True, text=True)
            self.assertEqual(("succeeded", 42), (json.loads(executed.stdout)["status"], json.loads(executed.stdout)["value"]))


if __name__ == "__main__":
    unittest.main()
