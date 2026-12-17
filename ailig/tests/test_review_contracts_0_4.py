"""Regression tests for the cross-runtime contracts used by local edits."""
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from ailig import ai_typed_patch_0_4 as graph
from ailig import g_flow_0_5 as flow
from ailig import hosted_flow_0_4 as host
from ailig.canonical import canonical_bytes, canonical_hash

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"


def binary(name):
    return ROOT / "validator-rs/target/debug" / (name + (".exe" if os.name == "nt" else ""))


class ReviewContracts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_m0_exact_json_types(self):
        from ailig import language_inventory_0_1 as inv, normative_matrix_0_1 as matrix
        a = inv.build_language_inventory()
        b = matrix.build_normative_matrix()
        a["operations"][0]["frozen"] = int(a["operations"][0]["frozen"])
        b["read_only"] = 1
        for validator, record in [(inv.validate_language_inventory, a),
                                  (matrix.validate_normative_matrix, b)]:
            with self.subTest(validator=validator.__name__), self.assertRaises(ValueError):
                validator(record)

    def test_m1_m3_source_map_identity(self):
        from ailig import g_profile_0_4 as profile
        from ailig import g_structured_source_map_0_3 as structured
        for name, build, validate in [
            ("profile_systems_integer", profile.source_map, profile.validate_source_map),
            ("soft_float_structured", structured.build_g_structured_source_map_0_3,
             structured.validate_g_structured_source_map_0_3),
        ]:
            source = (EX / (name + ".ailig")).read_text(encoding="utf-8")
            mapping = build(source, "test.ailig")
            validate(mapping, source)
            mapping["read_only"] = 1
            with self.subTest(module=name), self.assertRaises(ValueError):
                validate(mapping, source)

    def test_m1_m2_line_contract(self):
        from ailig import g_memory_0_4 as memory, g_profile_0_4 as profile
        for compiler, file, exe, cmd in [
            (profile.compile, "profile_systems_integer", "ailig-validator", "compile-g-profile-0.4"),
            (memory.compile, "m5_atomic_flow", "ailig", "compile-g-memory-0.4"),
        ]:
            source = (EX / (file + ".ailig")).read_text(encoding="utf-8")
            path = self.tmp / "sample.ailig"
            for sep in ("\n", "\r\n", "\r", "\x1c", "\u2028"):
                text = source.replace("\n", sep)
                path.write_bytes(text.encode())
                run = subprocess.run([binary(exe), cmd, path], capture_output=True, timeout=30)
                try:
                    compiler(text)
                except ValueError:
                    ok = False
                else:
                    ok = True
                with self.subTest(file=file, sep=repr(sep)):
                    self.assertEqual(ok, run.returncode == 0)
                    self.assertEqual(ok, sep in ("\n", "\r\n"))

    def test_m8_one_operation_cannot_change_blocks(self):
        snap = graph.build_snapshot((EX / "soft_float_structured.ailig").read_text(encoding="utf-8"))
        node = next(n for n in snap["nodes"] if n["operation"] == "doubled")
        key = node["node_id"]
        base = graph.build_patch(snap, {key: node["statement"]})
        for sep in ("\n", "\x1c", "\x1d", "\x1e", "\u2028"):
            statement = sep.join((node["statement"], "    jump tail(value)",
                                  "  block tail(doubled:f32)"))
            patch = deepcopy(base)
            patch["edits"][0]["statement"] = statement
            del patch["patch_sha256"]
            patch["patch_sha256"] = canonical_hash(patch)
            wire = {"command": "apply", "snapshot": snap, "patch": patch, "allowed_node_ids": [key]}
            run = subprocess.run([binary("ailig-graph")], input=canonical_bytes(wire),
                                 capture_output=True, timeout=30)
            with self.subTest(sep=repr(sep), runtime="Rust"):
                self.assertNotEqual(run.returncode, 0)
            with self.subTest(sep=repr(sep), runtime="Python"):
                with self.assertRaises(ValueError):
                    graph.apply(snap, patch, [key])
                with self.assertRaises(ValueError):
                    graph.build_patch(snap, {key: statement})

    def test_m7_extra_bindings(self):
        source = EX / "m7_hosted.flow"
        bindings = host.example(EX)["imports"]
        flow.compile(source.read_text(encoding="utf-8"), bindings)
        bindings["unused"] = bindings["timer"]
        extra = self.tmp / "bindings.json"
        extra.write_bytes(canonical_bytes(bindings))
        run = subprocess.run([binary("ailig"), "flow-0.5", "check", source, extra],
                             capture_output=True, timeout=30)
        with self.subTest(runtime="Rust"):
            self.assertNotEqual(0, run.returncode)
        with self.subTest(runtime="Python"):
            with self.assertRaises(ValueError):
                flow.compile(source.read_text(encoding="utf-8"), bindings)

    def test_local_edit_cannot_retarget_dispatch(self):
        table = (EX / "indirect_call.ailig").read_text(encoding="utf-8")
        original = "call.table double,identity index value"
        for before, after in [(original, "call.table identity index value"),
                              (original, "call double value"),
                              ("call double value", "call identity value")]:
            source = table.replace(original, before)
            candidate = source.replace(before, after)
            # Both programs type-check independently. Only the editing scope differs.
            graph.build_snapshot(candidate)
            snap = graph.build_snapshot(source)
            node = next(n for n in snap["nodes"] if n["function"] == "choose")
            key = node["node_id"]
            patch = graph.build_patch(snap, {key: node["statement"].replace(before, after)})
            with self.subTest(before=before, after=after):
                with self.assertRaisesRegex(ValueError, "structure"):
                    graph.apply(snap, patch, [key])
                request = dict(command="apply", snapshot=snap, patch=patch, allowed_node_ids=[key])
                run = subprocess.run([binary("ailig-graph")], input=canonical_bytes(request),
                                     capture_output=True, timeout=30)
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(b"structure", run.stderr)
                self.assertEqual(graph.repair(snap, [patch], [key])["status"], "abstained")

    def test_local_edit_preserves_indirect_selector(self):
        source = (EX / "indirect_call.ailig").read_text(encoding="utf-8")
        source = source.replace("index:u32,", "index:u32,other:u32,")
        snap = graph.build_snapshot(source)
        node = next(n for n in snap["nodes"] if n["function"] == "choose")
        key = node["node_id"]
        new_text = node["statement"].replace("index value", "other value")
        graph.build_snapshot(source.replace(node["statement"], new_text))
        patch = graph.build_patch(snap, {key: new_text})
        with self.assertRaisesRegex(ValueError, "structure"):
            graph.apply(snap, patch, [key])
        wire = dict(command="apply", snapshot=snap, patch=patch, allowed_node_ids=[key])
        run = subprocess.run([binary("ailig-graph")], input=canonical_bytes(wire),
                             capture_output=True, timeout=30)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn(b"structure", run.stderr)

    def test_m8_snapshot_exact_types(self):
        snap = graph.build_snapshot((EX / "soft_float_structured.ailig").read_text(encoding="utf-8"))
        snap["read_only"] = 1
        del snap["snapshot_sha256"]
        snap["snapshot_sha256"] = canonical_hash(snap)
        run = subprocess.run([binary("ailig-graph")],
                             input=canonical_bytes({"command": "project", "snapshot": snap}),
                             capture_output=True, timeout=30)
        with self.subTest(runtime="Rust"):
            self.assertNotEqual(0, run.returncode)
        with self.subTest(runtime="Python"):
            with self.assertRaises(ValueError):
                graph.validate_snapshot(snap)
