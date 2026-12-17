import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from ailig.ai_typed_patch_0_4 import build_snapshot
from ailig.canonical import canonical_hash
from tools.m8.projection import project, verify


class Projection(unittest.TestCase):
    def setUp(self):
        self.path = Path("ailig/examples/indirect_call.ailig")
        self.source = self.path.read_text(encoding="utf-8")
        self.snap = build_snapshot(self.source, self.path.as_posix())
        self.ids = [n["node_id"] for n in self.snap["nodes"]]

    def test_origin_and_calls(self):
        result = project(self.snap, self.ids)
        self.assertEqual(result, verify(self.snap, self.ids[::-1], result))
        for row in result["nodes"]:
            loc = row["origin"]
            line = self.source.splitlines()[loc["line"] - 1]
            self.assertEqual(line[loc["column"]-1:loc["end_column"]-1], row["statement"])
            self.assertEqual(row["direct_effects"], [])
        table = next(r for r in result["nodes"] if r["opcode"] == "call.table")
        self.assertEqual(table["targets"], ["double", "identity"])

    def test_rehashed_forgery(self):
        for field, value in (("targets", ["other"]), ("direct_effects", ["io"]), ("origin", {})):
            result = project(self.snap, self.ids)
            result["nodes"][0][field] = value
            del result["projection_sha256"]
            result["projection_sha256"] = canonical_hash(result)
            with self.assertRaisesRegex(ValueError, "replay"):
                verify(self.snap, self.ids, result)

    def test_invalid_scope_and_stale_source(self):
        for ids in ([], self.ids * 2, ["0" * 64]):
            with self.assertRaises(ValueError):
                project(self.snap, ids)
        old = project(self.snap, self.ids)
        new = build_snapshot("# moved\n" + self.source, self.path.as_posix())
        with self.assertRaisesRegex(ValueError, "replay"):
            verify(new, self.ids, old)

    def test_cli(self):
        req = dict(command="project", snapshot=self.snap, node_ids=self.ids[:1])
        cmd = [sys.executable, "-m", "tools.m8.projection"]
        out = json.loads(subprocess.check_output(cmd, input=json.dumps(req).encode(), timeout=30))
        self.assertEqual(len(out["nodes"]), 1)
        req.update(command="verify", report=out)
        self.assertEqual(json.loads(subprocess.check_output(cmd, input=json.dumps(req).encode(), timeout=30)), out)
        out["read_only"] = False
        run = subprocess.run(cmd, input=json.dumps(req).encode(), capture_output=True, timeout=30)
        self.assertEqual((run.returncode, run.stdout), (1, b""))
        self.assertEqual(json.loads(run.stderr)["error"], "invalid_projection")

    def test_native_context(self):
        default = "ailig/validator-rs/target/debug/ailig-graph" + (".exe" if os.name == "nt" else "")
        binary = os.environ.get("AILIG_GRAPH_BIN", default)
        req = dict(command="select", snapshot=self.snap, node_ids=self.ids[::-1])
        native = json.loads(subprocess.check_output([binary], input=json.dumps(req).encode(), timeout=30))
        self.assertEqual(native["context_sha256"], project(self.snap, self.ids)["context_sha256"])

    def test_native_projection_and_replay(self):
        default = "ailig/validator-rs/target/debug/ailig-graph" + (".exe" if os.name == "nt" else "")
        binary = os.environ.get("AILIG_GRAPH_BIN", default)
        for inputs in (self.ids, self.ids[:1], self.ids[::-1]):
            expected = project(self.snap, inputs)
            req = dict(command="audit_projection", snapshot=self.snap, node_ids=inputs)
            raw = subprocess.check_output([binary], input=json.dumps(req).encode(), timeout=30)
            self.assertEqual(json.loads(raw), expected)
            req.update(command="verify_projection", report=expected)
            raw = subprocess.check_output([binary], input=json.dumps(req).encode(), timeout=30)
            self.assertEqual(json.loads(raw), expected)
            expected["nodes"][0]["origin"]["line"] += 1
            del expected["projection_sha256"]
            expected["projection_sha256"] = canonical_hash(expected)
            run = subprocess.run([binary], input=json.dumps(req).encode(), capture_output=True, timeout=30)
            self.assertEqual((run.returncode, run.stdout), (1, b""))
            self.assertIn(b"projection replay mismatch", run.stderr)
