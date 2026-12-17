from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import unittest

from ailig import graph_transaction_0_5 as cfg
from ailig.ai_typed_patch_0_4 import build_snapshot
from ailig.canonical import canonical_bytes

ROOT = Path(__file__).resolve().parents[1]


class GraphTransactions(unittest.TestCase):
    def setUp(self):
        src = (ROOT / "examples/soft_float_structured.ailig").read_text(encoding="utf-8")
        self.base = [build_snapshot(src.replace("structured.source", name), name + ".ailig")
                     for name in ("alpha", "beta")]
        self.edits = {(name, "choose", "entry"):
                      "branch enabled then return(value) else double-path(value)"
                      for name in ("alpha", "beta")}
        self.scope = set(self.edits)
        self.patch = cfg.propose(self.base, self.edits)

    def test_commit_matches_rust_and_rejects_stale_retry(self):
        out = cfg.apply(self.base, self.patch, self.scope)
        self.assertEqual(out, cfg.apply(self.base[::-1], self.patch, self.scope))
        binary = ROOT / "validator-rs/target/debug" / ("ailig-graph.exe" if os.name == "nt" else "ailig-graph")
        for snap in out["snapshots"]:
            wire = dict(command="snapshot", source=snap["source"], source_name=snap["source_name"])
            actual = subprocess.check_output([binary], input=canonical_bytes(wire), timeout=30)
            self.assertEqual(json.loads(actual), snap)
        with self.assertRaisesRegex(ValueError, "stale"):
            cfg.apply(out["snapshots"], self.patch, self.scope)

    def test_rollback_on_second_module(self):
        before = deepcopy(self.base)
        self.edits["beta", "choose", "entry"] = "jump missing(value)"
        with self.assertRaises(ValueError):
            cfg.apply(self.base, cfg.propose(self.base, self.edits), self.scope)
        self.assertEqual(self.base, before)

    def test_scope_duplicate_and_tampering(self):
        with self.assertRaisesRegex(ValueError, "scope"):
            cfg.apply(self.base, self.patch, {("alpha", "choose", "entry")})
        with self.assertRaises(ValueError):
            cfg.propose(self.base * 2, self.edits)
        self.patch["edits"].append(self.patch["edits"][0])
        with self.assertRaises(ValueError):
            cfg.apply(self.base, self.patch, self.scope)
        for sep in ("\n", "\x1c", "\u2028"):
            with self.assertRaises(ValueError):
                cfg.propose(self.base, {("alpha", "choose", "entry"): "jump return(value)" + sep + "#"})

    def examples(self):
        from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
        interface = compile_g_structured_0_3(self.base[0]["source"])[0]
        types = {t["type"]["name"]: t["type_sha256"] for t in interface["types"]
                 if t["type"]["kind"] == "primitive"}
        one = dict(type_sha256=types["f32"], value={"bits": "3f800000"})
        return [dict(module=name, entrypoint="choose",
                     arguments=[dict(type_sha256=types["bool"], value=True), one], expected=one)
                for name in ("alpha", "beta")]

    def test_behavioral_selection_and_replay(self):
        partial = cfg.propose(self.base, {k: v for k, v in self.edits.items() if k[0] == "alpha"})
        args = (self.base, [{}, partial, self.patch], self.scope, self.examples())
        report = cfg.repair(*args)
        self.assertEqual([a["status"] for a in report["attempts"]],
                         ["rejected", "example-failed", "accepted"])
        self.assertEqual(cfg.verify_repair(report, *args), report)
        report["attempts"][1]["outcomes"].clear()
        del report["report_sha256"]
        report["report_sha256"] = cfg.canonical_hash(report)
        with self.assertRaisesRegex(ValueError, "replay"):
            cfg.verify_repair(report, *args)

    def test_abstention_and_coverage(self):
        cases = self.examples()
        with self.assertRaisesRegex(ValueError, "every module"):
            cfg.repair(self.base, [self.patch], self.scope, cases[:1])
        with self.assertRaises(ValueError):
            cfg.repair(self.base, [self.patch] * 9, self.scope, cases)
        cases[-1]["expected"] = dict(cases[-1]["expected"], value={"bits": "40000000"})
        report = cfg.repair(self.base, [self.patch], self.scope, cases)
        self.assertEqual(report["status"], "abstained")
        self.assertNotIn("result", report)


class LinkedTransactions(unittest.TestCase):
    def setUp(self):
        from ailig.tests.test_g_structured_linker_0_3 import ROOT, DEPENDENCY
        self.root = ROOT
        self.packages = {"math.package": "demo.math"}
        self.base = [build_snapshot(DEPENDENCY)]
        self.site = ("math.package", "double", "entry")
        self.patch = cfg.propose(self.base, {self.site: "return value"})
        self.before = cfg.link_workspace(ROOT, self.base, self.packages)
        self.digest = self.before["link"]["link_sha256"]

    def test_linked_execution(self):
        from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
        from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
        result = cfg.apply_linked(self.root, self.base, self.packages, self.digest, self.patch, {self.site})
        for workspace, expected in ((self.before, 42), (result["workspace"], 21)):
            linked = workspace["link"]["linked"]
            ty = next(t["type_sha256"] for t in linked["interface"]["types"] if t["type"].get("name") == "u64")
            limits = build_structured_linked_execution_limits_0_3(8, 100, 100, 64, 256)
            out = execute_structured_linked_module_0_3(linked, "main", [dict(type_sha256=ty, value=21)], limits)
            self.assertEqual(out["result"]["value"], expected)

    def test_reject_stale_root_and_wrong_type(self):
        with self.assertRaisesRegex(ValueError, "stale"):
            cfg.apply_linked(self.root + "\n", self.base, self.packages, self.digest, self.patch, {self.site})
        with self.assertRaisesRegex(ValueError, "signature"):
            cfg.link_workspace(self.root.replace("value:u64", "value:bool", 1), self.base, self.packages)
