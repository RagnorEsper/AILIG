import concurrent.futures
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from ailig_ai_sdk import BackendError, ConflictError, Operator, Workspace

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "ailig/validator-rs/target/debug"
SUFFIX = ".exe" if os.name == "nt" else ""
GRAPH = os.environ.get("AILIG_GRAPH_BIN", str(TARGET / ("ailig-ai-graph" + SUFFIX)))
SOURCE = (ROOT / "ailig/examples/soft_float_structured.ailig").read_text(encoding="utf-8")


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "workspace.sqlite"
        probe = Workspace(self.path, GRAPH).inspect_source(SOURCE)
        self.assertEqual(probe["status"], "success")
        self.node = next(n["node_id"] for n in probe["nodes"] if n["operation"] == "doubled")
        self.other = next(n["node_id"] for n in probe["nodes"] if n["operation"] != "doubled")
        self.ws = Workspace.create(self.path, GRAPH, SOURCE, [self.node], authorized=True)
        self.replacement = {self.node: "let doubled:f32 = float.soft.f32.neg value"}

    def proposal(self):
        state = self.ws.inspect()
        result = self.ws.propose(state["snapshot_sha256"], self.replacement)
        self.assertEqual(result["status"], "success")
        return result["patch"]

    def test_commit_rollback_and_conflicts(self):
        patch = self.proposal()
        preview = self.ws.validate(patch)
        self.assertEqual(preview["status"], "success")
        self.assertEqual(self.ws.inspect()["head"], 1)
        with self.assertRaises(PermissionError):
            Operator(self.ws).commit(patch, expected_head=1)
        operator = Operator(self.ws, authorized=True)
        committed = operator.commit(patch, expected_head=1)
        self.assertEqual(committed["snapshot_sha256"], preview["snapshot_sha256"])
        with self.assertRaises(ConflictError):
            operator.commit(patch, expected_head=1)
        self.assertEqual(self.ws.validate(patch)["status"], "conflict")
        restored = operator.rollback(expected_head=committed["head"])
        self.assertEqual(restored["snapshot_sha256"], self.ws.validate(patch)["receipt"]["before_snapshot_sha256"])
        self.assertGreater(restored["head"], committed["head"])
        with self.assertRaises(ValueError):
            operator.rollback(expected_head=restored["head"])

    def test_scope_tampering_and_atomic_conflict(self):
        state = self.ws.inspect()
        denied = self.ws.propose(state["snapshot_sha256"], {self.other: "let fake:i32 = 1"})
        self.assertNotEqual(denied["status"], "success")
        patch = self.proposal()
        tampered = json.loads(json.dumps(patch))
        tampered["edits"][0]["statement"] = "let doubled:f32 = float.soft.f32.neg unknown"
        self.assertNotEqual(self.ws.validate(tampered)["status"], "success")
        op = Operator(self.ws, authorized=True)
        def commit():
            try:
                op.commit(patch, expected_head=1)
                return "committed"
            except ConflictError:
                return "conflict"
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(list(pool.map(lambda _: commit(), range(2))), ["committed", "conflict"])

    def test_rollback_replays_receipt(self):
        op = Operator(self.ws, authorized=True)
        head = op.commit(self.proposal(), expected_head=1)["head"]
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE revisions SET receipt='{}' WHERE id=?", (head,))
            db.commit()
        with self.assertRaises(BackendError):
            op.rollback(expected_head=head)
        self.assertEqual(self.ws.inspect()["head"], head)

    def test_mcp_workspace_readonly_tools(self):
        async def run():
            params = StdioServerParameters(command=sys.executable, args=["-m", "ailig_ai_sdk.mcp_server"],
                env={**os.environ, "AILIG_WORKSPACE_DB": str(self.path), "AILIG_GRAPH_BIN": GRAPH,
                     "AILIG_SDK_BIN": "unused"})
            with anyio.fail_after(30):
                async with stdio_client(params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        names = {t.name for t in (await session.list_tools()).tools}
                        self.assertIn("ailig_propose_patch", names)
                        self.assertNotIn("ailig_commit_patch", names)
                        state = json.loads((await session.call_tool("ailig_inspect_graph", {})).content[0].text)
                        result = await session.call_tool("ailig_propose_patch", {
                            "base": state["snapshot_sha256"], "replacements": self.replacement})
                        patch = json.loads(result.content[0].text)["patch"]
                        validated = await session.call_tool("ailig_validate_patch", {"patch": patch})
                        self.assertEqual(json.loads(validated.content[0].text)["status"], "success")
        anyio.run(run)
        self.assertEqual(self.ws.inspect()["head"], 1)


if __name__ == "__main__":
    unittest.main()
