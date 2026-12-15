"""Regression oracles independent of the source-to-CIR translation."""
import json
import os
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from ailig import ai_typed_patch_0_4 as graph, g_memory_0_4 as memory, g_profile_0_4 as profile
from ailig.bounded_execution_outcome_0_3 import execute_typed_function_body_outcome_0_3
from ailig.g_bounded_parser_0_3 import compile_g_bounded_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3 as limits
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3 as execute
from ailig.validator import ValidationError, canonical_bytes

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "validator-rs/target/debug" / ("ailig.exe" if os.name == "nt" else "ailig")
SOURCE = """ailig 0.4
module composition
profile freestanding
export fn main(a:u64,value:u64) -> u64
  block entry(a:u64,value:u64)
    let param:u64 = u64.add.wrapping a a
    let total:u64 = u64.add.wrapping value param
    return total
end
"""


def arguments(module, a=3, b=10):
    params = module["bodies"][0]["blocks"][0]["parameters"]
    return [{"type_sha256": p["type_sha256"], "value": v} for p, v in zip(params, (a, b), strict=True)]


class CompositionTests(unittest.TestCase):
    def rust(self, command, source, *args, valid=True):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.ailig"
            path.write_bytes(source.encode() if isinstance(source, str) else canonical_bytes(source))
            run = subprocess.run([BIN, command, path, *args], capture_output=True, timeout=30)
            self.assertEqual(run.returncode == 0, valid, run.stderr)
            self.assertNotIn(b"panicked", run.stderr)
            if valid:
                return json.loads(run.stdout)

    def test_continuity_index_links(self):
        memory_dir = ROOT.parent / "project_memory"
        for name in ("PROJECT_IDENTITY", "CURRENT_STATE", "ROADMAP", "PHASE_HISTORY",
                     "ARCHITECTURAL_DECISIONS", "RECOVERY_PROMPT"):
            links = re.findall(r"\]\(([^)]+)\)", (memory_dir / (name + ".md")).read_text(encoding="utf-8"))
            self.assertTrue(links, name)
            for link in links:
                if not link.startswith("https://"):
                    self.assertTrue((memory_dir / link.split("#")[0]).exists(), link)

    def test_binding_and_budget_boundaries_in_both_runtimes(self):
        module = profile.compile(SOURCE)[2]
        args = arguments(module)
        exact = [1, 2, 3, 16, 32]
        codes = ["call_depth", "operation_budget", "trace_budget", "argument_bytes", "live_value_bytes"]
        for index, code in enumerate(codes):
            for delta in (-1, 0, 1):
                with self.subTest(limit=code, delta=delta):
                    values = exact.copy()
                    values[index] += delta
                    budget = limits(*values)
                    py = execute(module, "main", args, budget)
                    rs = self.rust("run-g-profile-0.4", SOURCE, "main", json.dumps(args), json.dumps(budget))
                    self.assertEqual(py, rs)
                    if delta < 0:
                        self.assertEqual(py["failure"]["code"], code + "_exceeded")
                    else:
                        self.assertEqual(py["receipt"]["result"]["value"], 16)
        for name in ("pure", "hosted", "systems", "freestanding"):
            for local in ("param", "other", "p00000001"):
                text = SOURCE.replace("freestanding", name).replace("param", local)
                linked = profile.compile(text)[2]
                args = arguments(linked)
                outcome = self.rust("run-g-profile-0.4", text, "main", json.dumps(args), json.dumps(limits(*exact)))
                self.assertEqual(outcome, execute(linked, "main", args, limits(*exact)))
                self.assertEqual(outcome["receipt"]["result"]["value"], 16)

    def test_bounded_binding_survives_positional_encoding(self):
        text = SOURCE.replace("0.4", "0.3").replace("freestanding", "pure").replace(
            "  block entry(a:u64,value:u64)\n", "")
        interface, bodies = compile_g_bounded_0_3(text)
        self.assertEqual(self.rust("compile-g-bounded-0.3", text), {"interface": interface, "bodies": bodies})
        result = execute_typed_function_body_outcome_0_3(bodies["main"], [3, 10], max_live_capacity_bytes=64)
        self.assertEqual(result["receipt"]["result"]["value"], 16)

    def test_patch_operand_identity(self):
        text = SOURCE.replace("0.4", "0.3").replace("freestanding", "pure")
        snapshot = graph.build_snapshot(text)
        node = next(n for n in snapshot["nodes"] if n["operation"] == "total")
        key = node["node_id"]
        wrong = graph.build_patch(snapshot, {key: node["statement"].replace("value param", "param param")})
        structural = graph.repair(snapshot, [wrong], [key])
        after = structural["result"]["snapshot"]
        self.assertNotEqual(snapshot["linked_sha256"], after["linked_sha256"])
        self.assertNotEqual(node["revision_sha256"],
                            next(n["revision_sha256"] for n in after["nodes"] if n["node_id"] == key))
        self.assertNotEqual(snapshot["snapshot_sha256"], after["snapshot_sha256"])

    def test_non_array_memory_inputs(self):
        base = (ROOT / "examples/m4_stack_u64.ailig").read_text(encoding="utf-8")
        for raw in ("[]", "{}", '""', "null", "false"):
            extra = 'let extra:unit = const.unit {"effects":[],"inputs":' + raw + '}'
            source = base.replace("let cell:", extra + "\nlet cell:")
            if raw == "[]":
                self.assertEqual(memory.compile(source), self.rust("compile-g-memory-0.4", source))
            else:
                with self.assertRaises(ValidationError):
                    memory.compile(source)
                self.rust("compile-g-memory-0.4", source, valid=False)
