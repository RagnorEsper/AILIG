from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.project_build_0_2 import build_project_build_0_2
from ailig.project_build_0_3 import build_project_build_0_3
from ailig.project_build_0_4 import build_project_build_0_4, execute_project_build_values_0_4, validate_project_build_0_4
from ailig.project_lock_0_1 import build_project_lock_0_1
from ailig.project_manifest_0_2 import build_project_manifest_0_2
from ailig.project_manifest_0_3 import build_project_manifest_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")


def leaf(name: str, version: str, module: str, function: str, value: int) -> dict:
    sources = {"src/lib.ailig": f"""ailig 0.2
module {module}
profile pure
export fn {function}() -> i64
  let value:i64 = {value}
  return value
end
"""}
    project = build_project_manifest_0_2(name=name, version=version, sources=sorted(sources), entry_module=module, entrypoint=function)
    return build_project_build_0_2(project, sources)


def package_with_dependency(name: str, version: str, module: str, imported_module: str, imported_function: str, dependency: dict) -> dict:
    sources = {"src/lib.ailig": f"""ailig 0.2
module {module}
import {imported_module}::{imported_function} as imported
profile pure
export fn value() -> i64
  let result:i64 = call imported
  return result
end
"""}
    project = build_project_manifest_0_3(name=name, version=version, sources=sorted(sources), entry_module=module, entrypoint="value", dependencies=[{"name": dependency["project"]["name"], "requirement": f"={dependency['project']['version']}"}])
    lock = build_project_lock_0_1(project, [dependency])
    return build_project_build_0_3(project, lock, sources, [dependency])


class ProjectBuild04Tests(unittest.TestCase):
    def test_transitive_import_executes_and_inventory_is_canonical(self) -> None:
        math = leaf("math", "1.0.0", "math.api", "answer", 42)
        facade = package_with_dependency("facade", "1.0.0", "facade.api", "math.api", "answer", math)
        sources = {"src/main.ailig": """ailig 0.2
module application.main
import facade.api::value as value
profile pure
export fn main() -> i64
  let result:i64 = call value
  return result
end
"""}
        project = build_project_manifest_0_3(name="application", version="1.0.0", sources=sorted(sources), entry_module="application.main", dependencies=[{"name": "facade", "requirement": "=1.0.0"}])
        lock = build_project_lock_0_1(project, [facade])
        build = build_project_build_0_4(project, lock, sources, [facade])
        self.assertEqual(42, execute_project_build_values_0_4(build, [])["receipt"]["result"]["value"])
        self.assertEqual([("facade", True), ("math", False)], [(item["name"], item["direct"]) for item in build["packages"]])
        self.assertEqual(3, len(build["source_map"]["sources"]))
        validate_project_build_0_4(build)

    def test_conflicting_transitive_hashes_are_rejected(self) -> None:
        left_math = leaf("math", "1.0.0", "math.left", "answer", 41)
        right_math = leaf("math", "2.0.0", "math.right", "answer", 42)
        left = package_with_dependency("left", "1.0.0", "left.api", "math.left", "answer", left_math)
        right = package_with_dependency("right", "1.0.0", "right.api", "math.right", "answer", right_math)
        sources = {"src/main.ailig": "ailig 0.2\nmodule root.main\nprofile pure\nexport fn main() -> i64\n  let value:i64 = 0\n  return value\nend\n"}
        project = build_project_manifest_0_3(name="root", version="1.0.0", sources=sorted(sources), entry_module="root.main", dependencies=[{"name": "left", "requirement": "=1.0.0"}, {"name": "right", "requirement": "=1.0.0"}])
        lock = build_project_lock_0_1(project, [left, right])
        with self.assertRaisesRegex(ValidationError, "conflicting builds"):
            build_project_build_0_4(project, lock, sources, [left, right])

    def test_root_name_in_transitive_graph_is_rejected_as_cycle(self) -> None:
        shadow_root = leaf("root", "0.9.0", "shadow.root", "answer", 1)
        middle = package_with_dependency("middle", "1.0.0", "middle.api", "shadow.root", "answer", shadow_root)
        sources = {"src/main.ailig": "ailig 0.2\nmodule root.main\nprofile pure\nexport fn main() -> i64\n  let value:i64 = 0\n  return value\nend\n"}
        project = build_project_manifest_0_3(name="root", version="1.0.0", sources=sorted(sources), entry_module="root.main", dependencies=[{"name": "middle", "requirement": "=1.0.0"}])
        lock = build_project_lock_0_1(project, [middle])
        with self.assertRaisesRegex(ValidationError, "cycle"):
            build_project_build_0_4(project, lock, sources, [middle])

    def test_public_transitive_build_matches_python_and_survives_store_removal(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        math = leaf("math", "1.0.0", "math.api", "answer", 42)
        facade = package_with_dependency("facade", "1.0.0", "facade.api", "math.api", "answer", math)
        sources = {"src/main.ailig": """ailig 0.2
module application.main
import facade.api::value as value
profile pure
export fn main() -> i64
  let result:i64 = call value
  return result
end
"""}
        project = build_project_manifest_0_3(name="application", version="1.0.0", sources=sorted(sources), entry_module="application.main", dependencies=[{"name": "facade", "requirement": "=1.0.0"}])
        lock = build_project_lock_0_1(project, [facade])
        expected = build_project_build_0_4(project, lock, sources, [facade])
        with tempfile.TemporaryDirectory() as directory:
            root, store = Path(directory) / "app", Path(directory) / "store"
            (root / "src").mkdir(parents=True)
            (root / "src/main.ailig").write_bytes(sources["src/main.ailig"].encode())
            (root / "ailig-project.json").write_text(json.dumps(project), encoding="utf-8")
            (root / "ailig-lock.json").write_text(json.dumps(lock), encoding="utf-8")
            package_path = Path(directory) / "facade.json"
            package_path.write_text(json.dumps(facade), encoding="utf-8")
            subprocess.run([str(AILIG_BINARY), "install", str(package_path), str(store)], check=True, capture_output=True, text=True)
            summary = subprocess.run([str(AILIG_BINARY), "build", str(root), "--store", str(store)], check=True, capture_output=True, text=True)
            self.assertEqual("ailig.project-build/0.4", json.loads((root / "build/ailig-build.json").read_text())["schema"])
            self.assertEqual(expected["build_sha256"], json.loads(summary.stdout)["build_sha256"])
            self.assertEqual(expected, json.loads((root / "build/ailig-build.json").read_text()))
            run = subprocess.run([str(AILIG_BINARY), "run", str(root), "[]", "--store", str(store)], check=True, capture_output=True, text=True)
            self.assertEqual(42, json.loads(run.stdout)["value"])
            shutil.rmtree(root / "src"); (root / "ailig-project.json").unlink(); (root / "ailig-lock.json").unlink(); shutil.rmtree(store)
            portable = subprocess.run([str(AILIG_BINARY), "exec", str(root / "build/ailig-build.json"), "[]"], check=True, capture_output=True, text=True)
            self.assertEqual(42, json.loads(portable.stdout)["value"])


if __name__ == "__main__":
    unittest.main()
