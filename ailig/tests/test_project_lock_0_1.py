from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from ailig.project_build_0_2 import build_project_build_0_2
from ailig.project_lock_0_1 import build_project_lock_0_1, requirement_matches, validate_project_lock_0_1
from ailig.project_manifest_0_2 import build_project_manifest_0_2
from ailig.project_manifest_0_3 import build_project_manifest_0_3
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
RUST_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig-validator.exe" if os.name == "nt" else "ailig-validator")
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")


def package(name: str, version: str, module: str) -> dict:
    sources = {"src/main.ailig": f"""ailig 0.2
module {module}
profile pure
export fn main() -> i64
  let value:i64 = 42
  return value
end
"""}
    manifest = build_project_manifest_0_2(
        name=name, version=version, sources=sorted(sources), entry_module=module
    )
    return build_project_build_0_2(manifest, sources)


class ProjectLock01Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.project = build_project_manifest_0_3(
            name="application", version="1.0.0", sources=["src/main.ailig"],
            entry_module="app.main",
            dependencies=[{"name": "math", "requirement": "^1.0.0"}],
        )

    def test_semver_requirement_boundaries(self) -> None:
        self.assertTrue(requirement_matches("=1.2.3", "1.2.3"))
        self.assertFalse(requirement_matches("=1.2.3", "1.2.4"))
        self.assertTrue(requirement_matches("^1.2.3", "1.9.0"))
        self.assertFalse(requirement_matches("^1.2.3", "2.0.0"))
        self.assertTrue(requirement_matches("^0.2.3", "0.2.9"))
        self.assertFalse(requirement_matches("^0.2.3", "0.3.0"))
        self.assertTrue(requirement_matches("^0.0.3", "0.0.3"))
        self.assertFalse(requirement_matches("^0.0.3", "0.0.4"))

    def test_lock_selects_highest_compatible_and_is_rust_valid(self) -> None:
        lock = build_project_lock_0_1(
            self.project,
            [package("math", "1.0.0", "math.old"), package("math", "1.4.0", "math.current"), package("math", "2.0.0", "math.next")],
        )
        self.assertEqual("1.4.0", lock["dependencies"][0]["version"])
        validate_project_lock_0_1(lock, self.project)
        if RUST_BINARY.exists():
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "lock.json"
                path.write_text(json.dumps(lock), encoding="utf-8")
                result = subprocess.run([str(RUST_BINARY), "project-lock", str(path)], check=True, capture_output=True, text=True)
                self.assertTrue(json.loads(result.stdout)["valid"])

    def test_same_version_with_distinct_builds_is_ambiguous(self) -> None:
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            build_project_lock_0_1(
                self.project,
                [package("math", "1.0.0", "math.first"), package("math", "1.0.0", "math.second")],
            )

    def test_public_lock_is_atomic_idempotent_and_matches_python(self) -> None:
        if not AILIG_BINARY.exists():
            self.skipTest("AILIG binary is not built")
        builds = [package("math", "1.0.0", "math.old"), package("math", "1.3.0", "math.current")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store, project_root = root / "store", root / "application"
            project_root.mkdir()
            (project_root / "ailig-project.json").write_text(json.dumps(self.project), encoding="utf-8")
            for index, build in enumerate(builds):
                path = root / f"build-{index}.json"
                path.write_text(json.dumps(build), encoding="utf-8")
                subprocess.run([str(AILIG_BINARY), "install", str(path), str(store)], check=True, capture_output=True, text=True)
            first = subprocess.run([str(AILIG_BINARY), "lock", str(project_root), str(store)], check=True, capture_output=True, text=True)
            self.assertTrue(json.loads(first.stdout)["changed"])
            lock = json.loads((project_root / "ailig-lock.json").read_text(encoding="utf-8"))
            self.assertEqual(build_project_lock_0_1(self.project, builds), lock)
            second = subprocess.run([str(AILIG_BINARY), "lock", str(project_root), str(store)], check=True, capture_output=True, text=True)
            self.assertFalse(json.loads(second.stdout)["changed"])

    def test_lock_rejects_tampering_and_project_drift(self) -> None:
        lock = build_project_lock_0_1(self.project, [package("math", "1.0.0", "math.one")])
        lock["dependencies"][0]["version"] = "2.0.0"
        with self.assertRaises(ValidationError):
            validate_project_lock_0_1(lock, self.project)


if __name__ == "__main__":
    unittest.main()
