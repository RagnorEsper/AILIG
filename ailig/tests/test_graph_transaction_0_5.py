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


def check_native(case, request, expected=None):
    binary = ROOT / "validator-rs/target/debug" / ("ailig-graph.exe" if os.name == "nt" else "ailig-graph")
    run = subprocess.run([binary], input=canonical_bytes(request), capture_output=True, timeout=30)
    if expected is None:
        case.assertEqual(run.returncode, 1, run.stderr)
        case.assertFalse(run.stdout)
    else:
        case.assertEqual(run.returncode, 0, run.stderr)
        case.assertEqual(json.loads(run.stdout), expected)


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

    def test_native_atomic_apply(self):
        req = dict(command="apply_cfg", snapshots=self.base[::-1], patch=self.patch,
                   allowed=[list(k) for k in sorted(self.scope)])
        result = cfg.apply(self.base, self.patch, self.scope)
        check_native(self, req, result)
        check_native(self, dict(req, snapshots=result["snapshots"]))
        check_native(self, dict(req, allowed=req["allowed"][:1]))
        self.edits["beta", "choose", "entry"] = "jump missing(value)"
        check_native(self, dict(req, patch=cfg.propose(self.base, self.edits)))

    def test_native_patch_integrity(self):
        from ailig.canonical import canonical_hash
        patch = deepcopy(self.patch)
        req = dict(command="apply_cfg", snapshots=self.base, patch=patch,
                   allowed=[list(k) for k in self.scope])
        patch["patch_sha256"] = "0" * 64
        check_native(self, req)
        for edits in [self.patch["edits"][::-1], self.patch["edits"][:1] * 2]:
            patch["edits"] = edits
            del patch["patch_sha256"]
            patch["patch_sha256"] = canonical_hash(patch)
            check_native(self, req)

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

    def native_request(self, candidates):
        return dict(command="repair_cfg", snapshots=self.base[::-1], candidates=candidates,
                    allowed=[list(k) for k in sorted(self.scope, reverse=True)], cases=self.examples())

    def test_native_selection_and_replay(self):
        partial = cfg.propose(self.base, {k: v for k, v in self.edits.items() if k[0] == "alpha"})
        candidates = [{}, partial, self.patch, partial]
        req = self.native_request(candidates)
        report = cfg.repair(self.base, candidates, self.scope, req["cases"])
        check_native(self, req, report)
        req.update(command="verify_cfg_repair", report=report)
        check_native(self, req, report)
        report["attempts"][1]["outcomes"].clear()
        del report["report_sha256"]
        report["report_sha256"] = cfg.canonical_hash(report)
        check_native(self, req)

    def test_native_abstention(self):
        for candidates in ([], [{}], [self.patch]):
            req = self.native_request(candidates)
            req["cases"][1]["expected"] = dict(req["cases"][1]["expected"], value={"bits": "40000000"})
            report = cfg.repair(self.base, candidates, self.scope, req["cases"])
            self.assertEqual(report["status"], "abstained")
            check_native(self, req, report)

    def test_native_repair_limits(self):
        req = self.native_request([self.patch])
        for change in (dict(candidates=[self.patch] * 9), dict(cases=req["cases"][:1]),
                       dict(cases=req["cases"] * 17), dict(allowed=[["missing", "choose", "entry"]])):
            check_native(self, dict(req, **change))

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

    def native_link(self, root, snapshots, layers, expected=None):
        binary = ROOT / "validator-rs/target/debug" / ("ailig-graph.exe" if os.name == "nt" else "ailig-graph")
        req = dict(command="link_workspace", root=root, snapshots=snapshots,
                   packages=self.packages, intermediates=layers)
        run = subprocess.run([binary], input=canonical_bytes(req), capture_output=True, timeout=30)
        if expected is None:
            self.assertEqual(run.returncode, 1, run.stderr)
            self.assertFalse(run.stdout)
        else:
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout), expected)

    def linked_examples(self):
        interface = self.before["link"]["linked"]["interface"]
        ty = next(t["type_sha256"] for t in interface["types"] if t["type"].get("name") == "u64")
        return [dict(module=module, entrypoint=fn, arguments=[dict(type_sha256=ty, value=21)],
                     expected=dict(type_sha256=ty, value=21))
                for module, fn in [("math.package", "double"), ("app.root", "main")]]

    def test_linked_repair(self):
        layers = {"mid": self.root.replace("app.root", "middle")}
        root = self.root.replace("demo.math.double", "mid.main")
        digest = cfg.link_workspace(root, self.base, self.packages, intermediates=layers)["link"]["link_sha256"]
        cases = self.linked_examples()
        args = (root, self.base, self.packages, digest, [{}, self.patch], {self.site}, cases)
        req = dict(command="repair_linked", root=root, snapshots=self.base, packages=self.packages,
                   expected_link=digest, candidates=args[4], allowed=[list(self.site)], cases=cases,
                   intermediates=layers)
        report = cfg.repair_linked(*args, intermediates=layers)
        self.assertEqual(report["status"], "examples-passed")
        check_native(self, req, report)
        req.update(command="verify_linked_repair", report=report)
        check_native(self, req, report)
        self.assertEqual(cfg.verify_linked_repair(report, *args, intermediates=layers), report)
        report["attempts"][1]["outcomes"].pop()
        del report["report_sha256"]
        report["report_sha256"] = cfg.canonical_hash(report)
        check_native(self, req)
        with self.assertRaisesRegex(ValueError, "replay"):
            cfg.verify_linked_repair(report, *args, intermediates=layers)

    def test_consumer_can_veto_repair(self):
        cases = self.linked_examples()
        cases[1]["expected"]["value"] = 42
        args = (self.root, self.base, self.packages, self.digest, [self.patch], {self.site})
        req = dict(command="repair_linked", root=self.root, snapshots=self.base, packages=self.packages,
                   expected_link=self.digest, candidates=[self.patch], allowed=[list(self.site)], cases=cases)
        report = cfg.repair_linked(*args, cases)
        self.assertEqual(report["status"], "abstained")
        self.assertEqual(len(report["attempts"][0]["outcomes"]), 2)
        self.assertNotIn("result", report)
        check_native(self, req, report)
        check_native(self, dict(req, cases=cases[:1]))
        check_native(self, dict(req, expected_link="0" * 64, candidates=[]))
        with self.assertRaisesRegex(ValueError, "every module"):
            cfg.repair_linked(*args, cases[:1])

    def test_native_direct(self):
        self.native_link(self.root, self.base, {}, self.before)

    def test_linked_execution(self):
        result = cfg.apply_linked(self.root, self.base, self.packages, self.digest, self.patch, {self.site})
        req = dict(command="apply_linked", root=self.root, snapshots=self.base, packages=self.packages,
                   expected_link=self.digest, patch=self.patch, allowed=[list(self.site)])
        check_native(self, req, result)
        check_native(self, dict(req, root=self.root + "\n"))
        check_native(self, dict(req, allowed=[]))
        self.check_execution(self.before, result["workspace"])

    def check_execution(self, before, after):
        from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
        from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3
        for workspace, expected in ((before, 42), (after, 21)):
            linked = workspace["link"]["linked"]
            ty = next(t["type_sha256"] for t in linked["interface"]["types"] if t["type"].get("name") == "u64")
            limits = build_structured_linked_execution_limits_0_3(8, 100, 100, 64, 256)
            out = execute_structured_linked_module_0_3(linked, "main", [dict(type_sha256=ty, value=21)], limits)
            self.assertEqual(out["result"]["value"], expected)

    def test_transitive_execution(self):
        layers = {"mid": self.root.replace("app.root", "middle"),
                  "outer": self.root.replace("app.root", "outer").replace("demo.math.double", "mid.main")}
        root = self.root.replace("demo.math.double", "outer.main")
        before = cfg.link_workspace(root, self.base, self.packages, intermediates=layers)
        digest = before["link"]["link_sha256"]
        result = cfg.apply_linked(root, self.base, self.packages, digest, self.patch, {self.site},
                                  intermediates=dict(reversed(list(layers.items()))))
        after = result["workspace"]
        self.assertEqual(set(after["layers"]), set(layers))
        for key in layers:
            self.assertNotEqual(before["layers"][key], after["layers"][key])
        self.native_link(root, self.base, layers, before)
        self.native_link(root, result["transaction"]["snapshots"], layers, after)
        self.check_execution(before, after)
        req = dict(command="apply_linked", root=root, snapshots=self.base, packages=self.packages,
                   expected_link=digest, patch=self.patch, allowed=[list(self.site)], intermediates=layers)
        check_native(self, req, result)
        check_native(self, dict(req, snapshots=result["transaction"]["snapshots"]))
        layers["mid"] += "\n"
        check_native(self, req)
        with self.assertRaisesRegex(ValueError, "stale"):
            cfg.apply_linked(root, self.base, self.packages, digest, self.patch, {self.site},
                             intermediates=layers)

    def test_transitive_rejections(self):
        root = self.root.replace("demo.math.double", "mid.main")
        for layers, reason in [
            ({"mid": root}, "cycle"),
            ({"mid": self.root, "extra": self.root}, "unreachable"),
            ({"mid": self.root.replace("demo.math", "missing")}, "unknown"),
            ({"demo.math": self.root}, "inventory"),
            ({"mid": self.root.replace("value:u64", "value:bool", 1)}, "signature"),
        ]:
            self.native_link(root, self.base, layers)
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                cfg.link_workspace(root, self.base, self.packages, intermediates=layers)
        with self.assertRaisesRegex(ValueError, "undeclared"):
            cfg.link_workspace(root.replace("call mid.main", "call mid.demo.math.double"),
                               self.base, self.packages, intermediates={"mid": self.root})

    def test_reject_stale_root_and_wrong_type(self):
        with self.assertRaisesRegex(ValueError, "stale"):
            cfg.apply_linked(self.root + "\n", self.base, self.packages, self.digest, self.patch, {self.site})
        with self.assertRaisesRegex(ValueError, "signature"):
            cfg.link_workspace(self.root.replace("value:u64", "value:bool", 1), self.base, self.packages)


class PrivateRename(unittest.TestCase):
    def setUp(self):
        src = (ROOT / "examples/indirect_call.ailig").read_text(encoding="utf-8")
        self.table = build_snapshot(src)
        self.direct = build_snapshot("# double\n" + src.replace(
            "call.table double,identity index value", "call double value"))

    def test_native_rename(self):
        binary = ROOT / "validator-rs/target/debug" / ("ailig-graph.exe" if os.name == "nt" else "ailig-graph")
        for old, names, ok in [
            (self.direct, {"double": "identity", "identity": "double"}, True),
            (self.table, {"double": "dup"}, True),
            (self.table, {"double": "zzz"}, False),
            (self.table, {"choose": "app"}, False),
            (self.direct, {"double": "identity"}, False),
            (self.direct, {"double": "bad name"}, False),
        ]:
            with self.subTest(names=names):
                revision = old["snapshot_sha256"]
                req = dict(command="rename", snapshot=old, expected_revision=revision,
                           names=names, allowed=list(names))
                run = subprocess.run([binary], input=canonical_bytes(req), capture_output=True, timeout=30)
                if ok:
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(json.loads(run.stdout), cfg.rename_private(old, revision, names, set(names)))
                else:
                    self.assertEqual(run.returncode, 1)
                    self.assertFalse(run.stdout)

    def test_swap_and_inverse(self):
        names = {"double": "identity", "identity": "double"}
        old = self.direct
        result = cfg.rename_private(old, old["snapshot_sha256"], names, set(names))
        new = result["snapshot"]
        self.assertIn("call identity value", new["source"])
        self.assertTrue(new["source"].startswith("# double\n"))
        inverse = cfg.rename_private(new, new["snapshot_sha256"], names, set(names))
        self.assertEqual(inverse["snapshot"], old)
        for a, b in result["receipt"]["nodes"].items():
            self.assertEqual(inverse["receipt"]["nodes"][b], a)

    def test_table_parity(self):
        old = self.table
        new = cfg.rename_private(old, old["snapshot_sha256"], {"double": "dup"}, {"double"})["snapshot"]
        self.assertIn("call.table dup,identity", new["source"])
        binary = ROOT / "validator-rs/target/debug" / ("ailig-graph.exe" if os.name == "nt" else "ailig-graph")
        wire = dict(command="snapshot", source=new["source"], source_name=new["source_name"])
        self.assertEqual(json.loads(subprocess.check_output([binary], input=canonical_bytes(wire), timeout=30)), new)

    def test_denials(self):
        s = self.table
        for k, v in [("double", "identity"), ("choose", "app"), ("double", "zzz"),
                     ("double", "bad name"), ("missing", "new")]:
            with self.subTest(target=v), self.assertRaises(ValueError):
                cfg.rename_private(s, s["snapshot_sha256"], {k: v}, {k})
        with self.assertRaisesRegex(ValueError, "scope"):
            cfg.rename_private(s, s["snapshot_sha256"], {"double": "dup"}, set())
        with self.assertRaisesRegex(ValueError, "stale"):
            cfg.rename_private(s, "0"*64, {"double": "dup"}, {"double"})


class RenameHistory(unittest.TestCase):
    def setUp(self):
        self.old = build_snapshot((ROOT / "examples/indirect_call.ailig").read_text(encoding="utf-8"))
        self.head = self.old
        self.plan, self.log = [], []
        for a, b in [("double", "dup"), ("dup", "duplicate")]:
            step = dict(names={a: b}, allowed={a})
            result = cfg.rename_private(self.head, self.head["snapshot_sha256"], **step)
            self.plan.append(step)
            self.log.append(result["receipt"])
            self.head = result["snapshot"]

    def test_composition_and_restore(self):
        lineage = cfg.replay_renames(self.old, self.head, self.log, self.plan)
        self.assertEqual(lineage, {k: self.log[1]["nodes"][v] for k, v in self.log[0]["nodes"].items()})
        self.assertEqual(set(lineage.values()), {n["node_id"] for n in self.head["nodes"]})
        restored = cfg.rollback_renames(self.old, self.head, self.log, self.plan)
        self.assertEqual(restored, self.old)
        restored["nodes"].clear()
        self.assertTrue(self.old["nodes"])

    def test_reject_rehashed_forgery(self):
        from ailig.canonical import canonical_hash
        forged = deepcopy(self.log)
        nodes = forged[0]["nodes"]
        a, b = list(nodes)[:2]
        nodes[a], nodes[b] = nodes[b], nodes[a]
        del forged[0]["receipt_sha256"]
        forged[0]["receipt_sha256"] = canonical_hash(forged[0])
        with self.assertRaisesRegex(ValueError, "receipt"):
            cfg.rollback_renames(self.old, self.head, forged, self.plan)

    def test_reject_divergence(self):
        before = deepcopy(self.head)
        for log, plan in [(self.log[::-1], self.plan), ([], []), (self.log * 9, self.plan * 9),
                          (self.log[:1], self.plan), (self.log[:1], self.plan[:1]),
                          (self.log, [self.plan[0], dict(self.plan[1], allowed=set())])]:
            with self.assertRaises(ValueError):
                cfg.rollback_renames(self.old, self.head, log, plan)
        self.assertEqual(self.head, before)

    def native(self, command, **changes):
        binary = ROOT / "validator-rs/target/debug" / ("ailig-graph.exe" if os.name == "nt" else "ailig-graph")
        req = dict(command=command, original=self.old, current=self.head, receipts=self.log,
                   plan=[dict(step, allowed=sorted(step["allowed"])) for step in self.plan])
        req.update(changes)
        return subprocess.run([binary], input=canonical_bytes(req), capture_output=True, timeout=30)

    def test_native_history(self):
        for command in ("replay_renames", "rollback_renames"):
            run = self.native(command)
            self.assertEqual(run.returncode, 0, run.stderr)
            expected = getattr(cfg, command)(self.old, self.head, self.log, self.plan)
            self.assertEqual(json.loads(run.stdout), expected)

    def test_native_history_rejections(self):
        from ailig.canonical import canonical_hash
        forged = deepcopy(self.log)
        forged[1]["nodes"].clear()
        del forged[1]["receipt_sha256"]
        forged[1]["receipt_sha256"] = canonical_hash(forged[1])
        denied = [dict(step, allowed=[]) for step in self.plan]
        for changes in [dict(current=self.old), dict(receipts=forged), dict(receipts=self.log[::-1]),
                        dict(plan=denied), dict(receipts=[], plan=[]),
                        dict(receipts=self.log * 9, plan=denied * 9)]:
            for command in ("replay_renames", "rollback_renames"):
                run = self.native(command, **changes)
                self.assertEqual(run.returncode, 1, run.stderr)
                self.assertFalse(run.stdout)


class PrivateMove(unittest.TestCase):
    def setUp(self):
        from ailig.tests.test_g_structured_linker_0_3 import DEPENDENCY
        left = DEPENDENCY.replace("math.package", "left").replace("double", "entrypoint")
        right = DEPENDENCY.replace("math.package", "right").replace("double", "other")
        group = """
fn first(value:u64) -> u64
  block entry(value:u64)
    let result:u64 = call second value
    return result
end
fn second(value:u64) -> u64
  block entry(value:u64)
    let result:u64 = u64.add.checked value value
    return result
end
"""
        self.base = [build_snapshot(left + group, "a.ailig"), build_snapshot(right, "b.ailig")]
        self.revision = cfg.canonical_hash(dict(left=self.base[0]["snapshot_sha256"],
                                                right=self.base[1]["snapshot_sha256"]))
        self.names = {"first", "second"}
        self.allowed = {("left", "right", name) for name in self.names}
        self.args = (self.base, self.revision, "left", "right", self.names, self.allowed)

    def test_move_and_replay(self):
        report = cfg.move_private(*self.args)
        self.assertEqual(cfg.verify_move(report, *self.args), report)
        self.assertEqual(cfg.move_private(self.base[::-1], *self.args[1:]), report)
        left, right = report["snapshots"]
        self.assertNotIn("fn first(", left["source"])
        self.assertIn("call second value", right["source"])
        self.assertEqual(len(report["receipt"]["nodes"]), 4)
        for snap in report["snapshots"]:
            check_native(self, dict(command="snapshot", source=snap["source"],
                                    source_name=snap["source_name"]), snap)
        inverse = cfg.move_private(report["snapshots"], report["receipt"]["after"], "right", "left",
                                   self.names, {("right", "left", n) for n in self.names})
        for old, new in report["receipt"]["nodes"].items():
            self.assertEqual(inverse["receipt"]["nodes"][new], old)
        report["receipt"]["nodes"].clear()
        del report["receipt"]["receipt_sha256"]
        report["receipt"]["receipt_sha256"] = cfg.canonical_hash(report["receipt"])
        with self.assertRaisesRegex(ValueError, "replay"):
            cfg.verify_move(report, *self.args)

    def test_reject_partial_or_unauthorized_moves(self):
        old = deepcopy(self.base)
        for name in ("first", "second", "entrypoint", "missing"):
            with self.assertRaises(ValueError):
                cfg.move_private(*self.args[:4], {name}, {("left", "right", name)})
        with self.assertRaisesRegex(ValueError, "scope"):
            cfg.move_private(*self.args[:-1], set())
        with self.assertRaisesRegex(ValueError, "stale"):
            cfg.move_private(self.base, "0" * 64, *self.args[2:])
        self.assertEqual(self.base, old)

    def test_reject_silent_rebinding(self):
        right = self.base[1]["source"].replace("other", "second")
        base = [self.base[0], build_snapshot(right, "b.ailig")]
        revision = cfg.workspace_revision(base)
        with self.assertRaisesRegex(ValueError, "boundary"):
            cfg.move_private(base, revision, "left", "right", {"first"}, self.allowed)
        with self.assertRaisesRegex(ValueError, "conflicting"):
            cfg.move_private(base, revision, "left", "right", self.names, self.allowed)

    def request(self):
        return dict(command="move_private", snapshots=self.base[::-1], expected_revision=self.revision,
                    source="left", destination="right", names=["second", "first"],
                    allowed=[list(k) for k in sorted(self.allowed)])

    def test_native_round_trip(self):
        req = self.request()
        result = cfg.move_private(*self.args)
        check_native(self, req, result)
        check_native(self, dict(req, command="verify_move", report=result), result)
        reverse = {("right", "left", n) for n in self.names}
        rev = result["receipt"]["after"]
        inverse = cfg.move_private(result["snapshots"], rev, "right", "left", self.names, reverse)
        check_native(self, dict(req, snapshots=result["snapshots"], source="right", destination="left",
                                expected_revision=rev, allowed=[list(k) for k in sorted(reverse)]), inverse)
        receipt = result["receipt"]
        receipt["nodes"].clear()
        del receipt["receipt_sha256"]
        receipt["receipt_sha256"] = cfg.canonical_hash(receipt)
        check_native(self, dict(req, command="verify_move", report=result))

    def test_native_move_denials(self):
        req = self.request()
        for change in (dict(names=["first"]), dict(names=["second"]), dict(names=["first", "first"]),
                       dict(names=["entrypoint"], allowed=[["left", "right", "entrypoint"]]),
                       dict(expected_revision="0" * 64), dict(allowed=[]), dict(destination="left")):
            check_native(self, dict(req, **change))
        base = [self.base[0], build_snapshot(self.base[1]["source"].replace("other", "second"))]
        req.update(snapshots=base, expected_revision=cfg.workspace_revision(base))
        check_native(self, req)
        check_native(self, dict(req, names=["first"]))

    def test_native_table_boundary(self):
        src = (ROOT / "examples/indirect_call.ailig").read_text(encoding="utf-8")
        base = [build_snapshot(src), self.base[1]]
        rev = cfg.workspace_revision(base)
        allowed = {("dispatch", "right", "double")}
        with self.assertRaisesRegex(ValueError, "boundary"):
            cfg.move_private(base, rev, "dispatch", "right", {"double"}, allowed)
        check_native(self, dict(self.request(), snapshots=base, expected_revision=rev, source="dispatch",
                                names=["double"], allowed=[["dispatch", "right", "double"]]))


class ExportChanges(unittest.TestCase):
    def setUp(self):
        src = (ROOT / "examples/indirect_call.ailig").read_text(encoding="utf-8")
        self.old = build_snapshot("# export fn double\n" + src)
        self.rev = self.old["snapshot_sha256"]

    def test_atomic_switch_and_inverse(self):
        changes = {"choose": False, "identity": True, "double": True}
        args = dict(snapshot=self.old, expected_revision=self.rev, changes=changes, allowed=changes.copy())
        result = cfg.edit_exports(**args)
        self.assertEqual(result["receipt"]["current"], ["double", "identity"])
        self.assertEqual(result["snapshot"]["nodes"], self.old["nodes"])
        check_native(self, dict(command="edit_exports", **args), result)
        check_native(self, dict(command="verify_exports", report=result, **args), result)
        inverse = {k: not v for k, v in changes.items()}
        new = result["snapshot"]
        restored = cfg.edit_exports(new, new["snapshot_sha256"], inverse, inverse.copy())
        self.assertEqual(restored["snapshot"], self.old)

    def test_reject_forged_receipt(self):
        args = dict(snapshot=self.old, expected_revision=self.rev,
                    changes={"double": True}, allowed={"double": True})
        report = cfg.edit_exports(**args)
        receipt = report["receipt"]
        receipt["previous"] = []
        del receipt["receipt_sha256"]
        receipt["receipt_sha256"] = cfg.canonical_hash(receipt)
        with self.assertRaisesRegex(ValueError, "replay"):
            cfg.verify_exports(report, **args)
        check_native(self, dict(command="verify_exports", report=report, **args))

    def test_export_failures(self):
        original = deepcopy(self.old)
        for changes, allowed, revision in [
            ({"double": True}, {"double": False}, self.rev),
            ({"double": True}, {"double": True}, "0" * 64),
            ({"choose": False}, {"choose": False}, self.rev),
            ({"double": 1}, {"double": True}, self.rev),
            ({"missing": True}, {"missing": True}, self.rev),
            ({"choose": True}, {"choose": True}, self.rev),
            ({"double": True, "identity": True}, {"double": True}, self.rev),
        ]:
            args = dict(snapshot=self.old, expected_revision=revision, changes=changes, allowed=allowed)
            with self.assertRaises(ValueError):
                cfg.edit_exports(**args)
            check_native(self, dict(command="edit_exports", **args))
        self.assertEqual(self.old, original)


class LinkedExports(unittest.TestCase):
    def setUp(self):
        from ailig.tests.test_g_structured_linker_0_3 import DEPENDENCY, ROOT as consumer
        src = DEPENDENCY + """fn extra(value:u64) -> u64
  block entry(value:u64)
    return value
end
"""
        self.snapshots = [build_snapshot(src.replace("math.package", name), name + ".ailig")
                          for name in ("alpha", "beta")]
        self.root = consumer.replace("import demo.math.double", "import demo.beta.double(value:u64) -> u64\nimport demo.math.double")
        self.packages = {"alpha": "demo.math", "beta": "demo.beta"}
        self.plan = {name: {"extra": True} for name in self.packages}

    def request(self, transitive=False):
        layers = {"mid": self.root.replace("app.root", "middle")} if transitive else {}
        if transitive:
            from ailig.tests.test_g_structured_linker_0_3 import ROOT as consumer
            root = consumer.replace("demo.math.double", "mid.main")
        else:
            root = self.root
        before = cfg.link_workspace(root, self.snapshots, self.packages, intermediates=layers)
        return dict(root=root, intermediates=layers, snapshots=self.snapshots[::-1], packages=self.packages,
                    expected_link=before["link"]["link_sha256"], changes=self.plan, allowed=deepcopy(self.plan))

    def test_batch_and_inverse(self):
        for transitive in (False, True):
            req = self.request(transitive)
            result = cfg.edit_linked_exports(**req)
            self.assertNotEqual(req["expected_link"], result["receipt"]["after"])
            check_native(self, dict(req, command="edit_linked_exports"), result)
            check_native(self, dict(req, command="verify_linked_exports", report=result), result)
            inverse = {k: {"extra": False} for k in self.plan}
            back = dict(req, changes=inverse, allowed=deepcopy(inverse), snapshots=result["snapshots"],
                        expected_link=result["receipt"]["after"])
            restored = cfg.edit_linked_exports(**back)
            self.assertEqual(restored["snapshots"], self.snapshots)
            self.assertEqual(restored["receipt"]["after"], req["expected_link"])
            check_native(self, dict(back, command="edit_linked_exports"), restored)

    def test_broken_import_or_scope_aborts_batch(self):
        req = self.request(True)
        old = deepcopy(self.snapshots)
        broken = dict(self.plan, beta={"extra": True, "double": False})
        for change in (dict(changes=broken, allowed=deepcopy(broken)), dict(expected_link="0"*64),
                       dict(allowed={"alpha": {"extra": True}}), dict(changes={})):
            invalid = dict(req, **change)
            with self.assertRaises(ValueError):
                cfg.edit_linked_exports(**invalid)
            check_native(self, dict(invalid, command="edit_linked_exports"))
        self.assertEqual(old, self.snapshots)

    def test_forged_provider_receipt(self):
        req = self.request()
        report = cfg.edit_linked_exports(**req)
        receipt = report["receipt"]
        del receipt["providers"]["beta"], receipt["receipt_sha256"]
        receipt["receipt_sha256"] = cfg.canonical_hash(receipt)
        with self.assertRaisesRegex(ValueError, "replay"):
            cfg.verify_linked_exports(report, **req)
        check_native(self, dict(req, command="verify_linked_exports", report=report))
