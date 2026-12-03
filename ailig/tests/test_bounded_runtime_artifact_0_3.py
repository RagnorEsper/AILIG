from __future__ import annotations
import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from ailig.bounded_project_0_3 import build_bounded_project_manifest_0_3, build_bounded_project_0_3
from ailig.bounded_runtime_artifact_0_3 import build_bounded_runtime_artifact_0_3, execute_bounded_runtime_artifact_0_3, validate_bounded_runtime_artifact_0_3
from ailig.tests.test_g_bounded_parser_0_3 import CONCAT
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parents[1]
AILIG_BINARY = ROOT / "validator-rs" / "target" / "debug" / ("ailig.exe" if os.name == "nt" else "ailig")

class BoundedRuntimeArtifact03Tests(unittest.TestCase):
    def setUp(self) -> None:
        project = build_bounded_project_manifest_0_3(name="portable-text", version="1.0.0", source="src/main.ailig", entrypoint="main", max_live_capacity_bytes=32)
        self.artifact = build_bounded_runtime_artifact_0_3(build_bounded_project_0_3(project, CONCAT))
    def test_artifact_contains_no_source_text_or_store_reference(self) -> None:
        serialized = json.dumps(self.artifact, ensure_ascii=False)
        self.assertNotIn(CONCAT, serialized); self.assertNotIn('"text"', serialized); self.assertNotIn('"store"', serialized)
    def test_roundtrip_file_executes_without_source_or_project_tree(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "program.ailig-runtime.json"; path.write_text(json.dumps(self.artifact, ensure_ascii=False), encoding="utf-8")
            isolated = json.loads(path.read_text(encoding="utf-8")); outcome = execute_bounded_runtime_artifact_0_3(isolated, ["olá", " mundo"])
            self.assertEqual("olá mundo", outcome["receipt"]["result"]["value"])
    def test_artifact_is_deterministic(self) -> None:
        validate_bounded_runtime_artifact_0_3(self.artifact)
        self.assertEqual(self.artifact["source_sha256"], self.artifact["source_map"]["source_sha256"])
    def test_tampered_cir_map_policy_and_identity_fail_closed(self) -> None:
        for mutate in (
            lambda item: item["bodies"]["main"]["operations"][0].update({"op":"string.equal"}),
            lambda item: item["source_map"]["entries"][0].update({"line":99}),
            lambda item: item.update({"max_live_capacity_bytes":64}),
            lambda item: item.update({"artifact_sha256":"0"*64}),
        ):
            changed=deepcopy(self.artifact); mutate(changed)
            with self.assertRaises((ValidationError, ValueError)): validate_bounded_runtime_artifact_0_3(changed)
    def test_python_and_rust_artifact_and_execution_are_identical(self) -> None:
        if not AILIG_BINARY.exists(): self.skipTest("AILIG binary is not built")
        project = build_bounded_project_manifest_0_3(name="portable-text", version="1.0.0", source="src/main.ailig", entrypoint="main", max_live_capacity_bytes=32)
        build = build_bounded_project_0_3(project, CONCAT)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); build_path=root/"build.json"; artifact_path=root/"program.json"; build_path.write_text(json.dumps(build,ensure_ascii=False),encoding="utf-8")
            built=subprocess.run([str(AILIG_BINARY),"build-bounded-runtime-artifact-0.3",str(build_path)],capture_output=True,text=True,encoding="utf-8")
            self.assertEqual(0,built.returncode,built.stderr); self.assertEqual(self.artifact,json.loads(built.stdout))
            artifact_path.write_text(json.dumps(self.artifact,ensure_ascii=False),encoding="utf-8")
            executed=subprocess.run([str(AILIG_BINARY),"execute-bounded-runtime-artifact-0.3",str(artifact_path),json.dumps(["olá"," mundo"],ensure_ascii=False)],capture_output=True,text=True,encoding="utf-8")
            self.assertEqual(0,executed.returncode,executed.stderr); self.assertEqual(execute_bounded_runtime_artifact_0_3(self.artifact,["olá"," mundo"]),json.loads(executed.stdout))

if __name__ == "__main__": unittest.main()
