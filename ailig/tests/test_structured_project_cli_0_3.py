"""Exercise the public structured project workflow, without Python runtime helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig.validator import canonical_hash

BINARY = Path(__file__).resolve().parents[1] / "validator-rs/target/debug" / (
    "ailig.exe" if os.name == "nt" else "ailig"
)


@unittest.skipUnless(BINARY.exists(), "AILIG binary is not built")
class StructuredProjectCli03Tests(unittest.TestCase):
    def call(self, *args, expected=0):
        result = subprocess.run([str(BINARY), *map(str, args)], capture_output=True,
                                text=True, encoding="utf-8")
        self.assertEqual(expected, result.returncode, result.stderr + result.stdout)
        return json.loads(result.stdout) if expected == 0 else result

    def test_create_check_test_run_build_and_isolated_exec(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            self.assertTrue(self.call("structured", "new", root)["created"])
            self.assertTrue(self.call("structured", "check", root)["valid"])
            self.assertTrue(self.call("structured", "test", root)["passed"])
            self.assertEqual(42, self.call("structured", "run", root, "[]")["receipt"]["result"]["value"])
            first = self.call("structured", "build", root)
            artifact = Path(first["path"])
            first_bytes = artifact.read_bytes()
            self.assertEqual(first, self.call("structured", "build", root))
            self.assertEqual(first_bytes, artifact.read_bytes())
            isolated = Path(directory) / "isolated.json"
            isolated.write_bytes(first_bytes)
            (root / "src/main.ailig").unlink()
            (root / "ailig-project.json").unlink()
            self.assertEqual(42, self.call("exec", isolated, "[]")["value"])

    def test_edit_requires_seal_and_failed_seal_preserves_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            self.call("structured", "new", root)
            manifest = root / "ailig-project.json"
            source = root / "src/main.ailig"
            original = manifest.read_bytes()
            changed = source.read_text(encoding="utf-8").replace("= 42", "= 43")
            source.write_bytes(changed.encode())
            self.call("structured", "check", root, expected=2)
            self.call("structured", "build", root, expected=2)
            self.call("structured", "seal", root)
            self.assertNotEqual(original, manifest.read_bytes())
            self.assertTrue(self.call("structured", "check", root)["valid"])
            self.call("structured", "test", root, expected=1)
            self.assertEqual(43, self.call("structured", "run", root, "[]")["receipt"]["result"]["value"])
            sealed = manifest.read_bytes()
            source.write_bytes(b"invalid source\n")
            self.call("structured", "seal", root, expected=2)
            self.assertEqual(sealed, manifest.read_bytes())

    def test_formatter_preserves_manifest_and_reports_seal_requirement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            self.call("structured", "new", root)
            manifest = root / "ailig-project.json"
            source = root / "src/main.ailig"
            sealed = manifest.read_bytes()
            canonical = source.read_bytes()
            source.write_bytes(canonical + b"\n")
            checked = self.call("structured", "fmt", "--check", root, expected=1)
            self.assertTrue(json.loads(checked.stdout)["changed"])
            self.assertEqual(canonical + b"\n", source.read_bytes())
            formatted = self.call("structured", "fmt", root)
            self.assertTrue(formatted["changed"])
            self.assertEqual(sealed, manifest.read_bytes())
            self.assertEqual(canonical, source.read_bytes())
            self.assertFalse(formatted["requires_seal"])
            source.write_bytes(canonical.replace(b"= 42", b"= 43") + b"\n")
            self.assertTrue(self.call("structured", "fmt", root)["requires_seal"])
            self.assertEqual(sealed, manifest.read_bytes())
            self.call("structured", "check", root, expected=2)
            self.call("structured", "seal", root)
            self.assertFalse(self.call("structured", "fmt", "--check", root)["changed"])

    def test_existing_directory_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            sentinel = Path(directory) / "user.txt"
            sentinel.write_bytes(b"keep")
            self.call("structured", "new", directory, expected=2)
            self.assertEqual(b"keep", sentinel.read_bytes())

    def test_rehashed_manifest_cannot_read_outside_project(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            self.call("structured", "new", root)
            path = root / "ailig-project.json"
            original = json.loads(path.read_bytes())
            for relative in ("../outside.ailig", "/outside.ailig", "C:/outside.ailig", "src//main.ailig", "src/CON.ailig", "src/com1.txt", "src/file.", "src/file "):
                with self.subTest(path=relative):
                    manifest = dict(original, source_path=relative)
                    unsigned = {key: value for key, value in manifest.items() if key != "manifest_sha256"}
                    manifest["manifest_sha256"] = canonical_hash(unsigned)
                    path.write_bytes(json.dumps(manifest).encode())
                    result = self.call("structured", "check", root, expected=2)
                    self.assertIn("safe relative path", result.stderr)


if __name__ == "__main__":
    unittest.main()
