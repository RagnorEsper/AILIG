"""Focused tests for target notices and ZIP manifest integration."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from ailig.packaging.bundle_notices import add_notices
from ailig.packaging.third_party import collect, payload
from ailig.tests import test_toolchain_bundle_0_4 as fixtures


class NoticesTests(unittest.TestCase):
    def test_target_graph_excludes_build_and_dev_edges(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "LICENSE-MIT").write_bytes(b"MIT fixture")
            packages = [
                {"id": name, "name": name, "version": "1.0.0", "source": None,
                 "manifest_path": str(root / "Cargo.toml"), "license": "MIT",
                 "license_file": None}
                for name in ("ailig-validator", "selected", "build-only", "dev-only")
            ]
            edges = [
                {"pkg": name, "dep_kinds": [{"kind": kind}]}
                for name, kind in (("selected", None), ("build-only", "build"), ("dev-only", "dev"))
            ]
            metadata = {
                "packages": packages,
                "resolve": {
                    "root": "ailig-validator",
                    "nodes": [{"id": p["id"], "deps": edges if p["id"] == "ailig-validator" else []}
                              for p in packages],
                },
            }
            report, texts = collect(metadata, "x86_64-pc-windows-msvc")
            self.assertEqual([p["name"] for p in report["packages"]], ["selected"])
            self.assertEqual(texts, {"licenses/selected-1.0.0/LICENSE-MIT": b"MIT fixture"})
            self.assertEqual(json.loads(payload(report, texts)["metadata/third-party-cargo.json"]), report)

    def test_zip_includes_hashed_notices_and_reproduces(self):
        fixture = fixtures.ToolchainBundleTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.build()
        extra = {
            "LICENSE": b"license fixture",
            "NOTICE": b"copyright fixture",
            "AUTHORS.md": b"authors fixture",
            "licenses/example/LICENSE": b"third-party fixture",
        }
        first, second = fixture.root / "first.zip", fixture.root / "second.zip"
        result = add_notices(fixture.package, first, extra)
        self.assertEqual(result["sha256"], add_notices(fixture.package, second, extra)["sha256"])
        with zipfile.ZipFile(first) as archive:
            for name, expected in extra.items():
                self.assertEqual(archive.read(name), expected)
        self.assertEqual(fixtures.bundle.verify(first, result["sha256"]), result["manifest"])


if __name__ == "__main__":
    unittest.main()
