"""Regression oracles independent of the source-to-CIR translation."""
import json
import os
import re
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import unquote

from ailig import ai_typed_patch_0_4 as graph, g_memory_0_4 as memory, g_profile_0_4 as profile
from ailig import memory_execution_0_4 as execution
from ailig.bounded_execution_outcome_0_3 import execute_typed_function_body_outcome_0_3
from ailig.g_bounded_parser_0_3 import compile_g_bounded_0_3
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3 as limits
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3 as execute
from ailig.tests.test_provenance_memory_0_4 import fixture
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
CAS = (ROOT / "examples/m5_structured_cas_u64.ailig").read_text(encoding="utf-8")
FLOW = (ROOT / "examples/m5_atomic_flow.ailig").read_text(encoding="utf-8")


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
                    self.assertTrue((memory_dir / unquote(link.split("#")[0])).exists(), link)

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

    def test_patch_operand_identity_and_behavioral_choice(self):
        text = SOURCE.replace("0.4", "0.3").replace("freestanding", "pure")
        snapshot = graph.build_snapshot(text)
        node = next(n for n in snapshot["nodes"] if n["operation"] == "total")
        key = node["node_id"]
        wrong, right = [graph.build_patch(snapshot, {key: node["statement"].replace("value param", expr)})
                        for expr in ("param param", "param value")]
        structural = graph.repair(snapshot, [wrong, right], [key])
        after = structural["result"]["snapshot"]
        self.assertNotEqual(snapshot["linked_sha256"], after["linked_sha256"])
        self.assertNotEqual(node["revision_sha256"],
                            next(n["revision_sha256"] for n in after["nodes"] if n["node_id"] == key))
        args = arguments(profile.compile(SOURCE.replace("freestanding", "pure"))[2])
        cases = [{"entrypoint": "main", "arguments": args, "expected": {**args[0], "value": 16}}]
        report = graph.repair_with_examples(snapshot, [wrong, right], [key], cases)
        self.assertEqual([a["status"] for a in report["attempts"]], ["example-failed", "accepted"])
        self.assertEqual(report["result"]["receipt"]["patch_sha256"], right["patch_sha256"])
        self.assertEqual(graph.repair_with_examples(snapshot, [wrong], [key], cases)["status"], "abstained")
        with self.assertRaises(ValueError):
            graph.repair_with_examples(snapshot, [right], [key], [])

    def test_invalid_arrays_and_ambiguous_memory_origins_fail_closed(self):
        for opcode, effects, extra in (("const.unit", "[]", ""), ("atomic.fence", '["synchronization"]', ',"order":"seq_cst"')):
            for raw in ("[]", "{}", '""', "null", "false"):
                op = 'let extra:unit = ' + opcode + ' {"effects":' + effects + ',"inputs":' + raw + extra + '}'
                source = CAS.replace("let cell:", op + "\nlet cell:")
                if raw != "[]":
                    with self.assertRaises(ValidationError):
                        memory.compile(source)
                else:
                    memory.compile(source)
                self.rust("compile-g-memory-0.4", source, valid=raw == "[]")
        invalid = CAS.replace('"name":"b"', '"name":"value"').replace("param:b", "param:value").replace(
            "let observed:", "let param:")
        with self.assertRaisesRegex(ValidationError, "duplicate value origin"):
            memory.compile(invalid)
        self.rust("compile-g-memory-0.4", invalid, valid=False)

    def test_all_compare_exchange_order_pairs(self):
        allowed = {"relaxed": {"relaxed"}, "acquire": {"relaxed", "acquire"}, "release": {"relaxed"},
                   "acq_rel": {"relaxed", "acquire"}, "seq_cst": {"relaxed", "acquire", "seq_cst"}}
        for success in allowed:
            for failure in allowed:
                valid = failure in allowed[success]
                source = CAS.replace('"acq_rel"', json.dumps(success)).replace('"failure_order":"acquire"',
                                                                                 '"failure_order":' + json.dumps(failure))
                rs = self.rust("compile-g-memory-0.4", source, valid=valid)
                if valid:
                    self.assertEqual(memory.compile(source), rs)
                else:
                    with self.assertRaises(ValidationError):
                        memory.compile(source)

    def test_return_borrow_receipts(self):
        source = (ROOT / "examples/m5_return_borrow.ailig").read_text()
        model = fixture("freestanding", 64).model
        for swapped in (False, True):
            text = source.replace('arguments":[{"source":"param:b"', 'arguments":[{"source":"param:a"') if swapped else source
            module = memory.compile(text)
            self.assertEqual(self.rust("compile-g-memory-0.4", text), module)
            for a, b in ((41, 1), (19, 0), (2**64 - 1, 2), (1, 2**64 - 1)):
                program = execution.build_program(module, model, [], "main", arguments(module, a, b),
                                                  limits(16, 100, 100, 4096, 8192))
                receipt = execution.execute(program)
                self.assertEqual(receipt, self.rust("execute-structured-memory-program-0.4", program))
                self.assertEqual(receipt["result"]["value"], a if swapped else (a+b) % 2**64)
                self.assertEqual(receipt["memory_state"]["total_bytes"], 0)

    def test_selected_borrow_receipts(self):
        source = (ROOT / "examples/m5_select_borrow.ailig").read_text()
        model = fixture("freestanding", 64).model
        module = memory.compile(source)
        self.assertEqual(module, self.rust("compile-g-memory-0.4", source))
        for a, b in ((41, 1), (19, 0), (2**64 - 1, 1), (1, 2**64 - 1), (17, 42)):
            program = execution.build_program(module, model, [], "main", arguments(module, a, b),
                                              limits(16, 100, 100, 4096, 8192))
            receipt = execution.execute(program)
            self.assertEqual(receipt, self.rust("execute-structured-memory-program-0.4", program))
            self.assertEqual(receipt["result"]["value"], (a + 1) % 2**64 if b == 1 else a)
            self.assertEqual(receipt["memory_state"]["total_bytes"], 0)

    def test_atomic_flow_receipts(self):
        model = fixture("freestanding", 64).model
        module = memory.compile(FLOW)
        for a, b, expected in [(41, 42, 84), (40, 42, 2**64 - 2), (41, 2**63, 0), (0, 0, 0)]:
            program = execution.build_program(module, model, [], "main", arguments(module, a, b),
                                              limits(16, 100, 100, 4096, 8192))
            py = execution.execute(program)
            self.assertEqual(py, self.rust("execute-structured-memory-program-0.4", program))
            self.assertEqual(py["result"]["value"], expected)
            self.assertEqual(py["memory_state"]["total_bytes"], 0)

    def test_check_routes_all_examples_and_rejects_invalid_dialects(self):
        for path in sorted((ROOT / "examples").glob("*.ailig")):
            with self.subTest(example=path.name):
                self.assertTrue(self.rust("check", path.read_text(encoding="utf-8"))["valid"])
        atomic = (ROOT / "examples/m5_atomic_u64.ailig").read_text(encoding="utf-8")
        single = "ailig atomic 0.1\nprofile freestanding\nsignature (atomic-cell-u64-wb) -> u64\neffect synchronization\natomic load acquire\n"
        self.assertTrue(self.rust("check", single)["valid"])
        for source in (single.replace("acquire", "release"), atomic.replace("cell1", "cell3"),
                       atomic.replace("store release argument", "store release previous"),
                       SOURCE.replace("0.4", "0.9"), SOURCE.replace("return total", "return missing"),
                       CAS.replace("acq_rel", "relaxed")):
            self.rust("check", source, valid=False)

    def test_shared_cir_provenance(self):
        from ailig.shared_cir_0_4 import execute, specialize
        from ailig.shared_memory_0_4 import lower_shared
        source = (ROOT / "examples/m5_shared_cir.ailig").read_text()
        bindings = json.loads((ROOT / "examples/m5_shared_bindings.json").read_bytes())
        expected = json.loads((ROOT / "examples/m5_shared_tso.json").read_bytes())
        module = memory.compile(source)
        rust = self.rust("compile-g-memory-0.4", source)
        self.assertEqual(module, rust)
        self.assertEqual(lower_shared(specialize(module, bindings)), lower_shared(expected))
        receipt = execute(module, bindings)
        self.assertEqual(receipt, execute(rust, bindings))
        self.assertEqual(receipt["execution"]["exploration"]["schedules"], 80)
        bindings["tasks"][1]["slots"].reverse()
        same = execute(module, bindings)
        self.assertNotEqual(receipt["receipt_sha256"], same["receipt_sha256"])
        self.assertEqual([o["results"] for o in same["execution"]["exploration"]["outcomes"]], [[0, 0]])

    def test_shared_cir_rejects_aliases_and_escapes(self):
        from ailig.shared_cir_0_4 import specialize
        source = (ROOT / "examples/m5_shared_cir.ailig").read_text()
        bindings = json.loads((ROOT / "examples/m5_shared_bindings.json").read_bytes())
        module = memory.compile(source)
        for patch in ({"slots": ["left", "left"]}, {"slots": ["left", "other"]},
                      {"function": "transfer"}, {"argument": True}, {"authority": "unsafe"}):
            with self.assertRaises(ValueError):
                specialize(module, dict(bindings, tasks=[dict(bindings["tasks"][0], **patch),
                                                        bindings["tasks"][1]]))
        for invalid in (source.replace("param:src", "param:dst"), source.replace('"borrow"', '"move"'),
                        source.replace('atomic.load {"effects":["memory","synchronization"]',
                                       'ref.load {"effects":["memory"]').replace(',"order":"acquire"', ''),
                        source.replace("result:value", "param:value")):
            with self.assertRaises(ValueError):
                specialize(memory.compile(invalid), bindings)
        module["memory_module_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            specialize(module, bindings)

    def test_shared_jump_slot_identity(self):
        from ailig.shared_cir_0_4 import execute
        source = (ROOT / "examples/m5_shared_cir.ailig").read_text()
        bindings = json.loads((ROOT / "examples/m5_shared_bindings.json").read_bytes())
        forwarded = source.replace('"source":"param:a"', '"source":"param:b"')
        module = memory.compile(forwarded)
        self.assertEqual(module, self.rust("compile-g-memory-0.4", forwarded))
        report = execute(module, bindings)["execution"]["exploration"]
        self.assertEqual([o["results"] for o in report["outcomes"]], [[1, 1]])
        alias = source.replace('{"source":"param:a","type":"ref"}',
                               '{"source":"param:a","type":"ref"},{"source":"param:a","type":"ref"}')
        alias = alias.replace('block read = [', 'block read = [{"name":"also","type":"ref"},')
        with self.assertRaises(ValueError):
            execute(memory.compile(alias), bindings)

    def test_shared_branch_paths(self):
        from ailig.shared_cir_0_4 import execute, specialize
        source = (ROOT / "examples/m5_shared_branch.ailig").read_text()
        bindings = json.loads((ROOT / "examples/m5_shared_bindings.json").read_bytes())
        for opcode, literal in (("eq", 1), ("lt", 2)):
            text = source.replace("u64.eq", "u64." + opcode).replace('"literal":1', f'"literal":{literal}')
            module = memory.compile(text)
            self.assertEqual(module, self.rust("compile-g-memory-0.4", text))
            for args, orders in (((1, 1), ["release", "release"]), ((2, 2), ["seq_cst", "seq_cst"]),
                                 ((1, 2), ["release", "seq_cst"]), ((2**64 - 1, 1), ["seq_cst", "release"])):
                for task, argument in zip(bindings["tasks"], args):
                    task["argument"] = argument
                plan = specialize(module, bindings)
                self.assertEqual([t["operations"][0]["order"] for t in plan["tasks"]], orders)
                report = execute(module, bindings)["execution"]["exploration"]
                self.assertEqual([0, 0] in [o["results"] for o in report["outcomes"]], args != (2, 2))
                self.assertTrue(all(o["cells"] == list(args) for o in report["outcomes"]))

    def test_shared_branch_inactive_arm(self):
        from ailig.shared_cir_0_4 import specialize
        source = (ROOT / "examples/m5_shared_branch.ailig").read_text()
        bindings = json.loads((ROOT / "examples/m5_shared_bindings.json").read_bytes())
        head, tail = source.split("block firm")
        bad = head + "block firm" + tail.replace('jump {"arguments":[{"source":"param:a"',
                                                  'jump {"arguments":[{"source":"param:b"')
        module = memory.compile(bad)
        self.assertEqual(module, self.rust("compile-g-memory-0.4", bad))
        with self.assertRaisesRegex(ValueError, "provenance differs"):
            specialize(module, bindings)
        bad = source.replace('"false_arguments":[{"source":"param:a"', '"false_arguments":[{"source":"param:b"')
        with self.assertRaisesRegex(ValueError, "aliased"):
            specialize(memory.compile(bad), bindings)

    def test_shared_branch_rejects_dynamic_guard(self):
        from ailig.shared_cir_0_4 import specialize
        source = (ROOT / "examples/m5_shared_branch.ailig").read_text()
        bindings = json.loads((ROOT / "examples/m5_shared_bindings.json").read_bytes())
        probe = ('let probe:u64 = atomic.load {"effects":["memory","synchronization"],'
                 '"inputs":[{"name":"reference","source":"param:a","type":"ref"}],"order":"acquire"}')
        source = source.replace("let select:", probe + "\nlet select:").replace(
            '"name":"left","source":"param:x"', '"name":"left","source":"probe:value"')
        with self.assertRaisesRegex(ValueError, "runtime value"):
            specialize(memory.compile(source), bindings)

    def test_shared_branch_path_limit(self):
        from ailig.shared_cir_0_4 import specialize
        source = (ROOT / "examples/m5_shared_branch.ailig").read_text()
        bindings = json.loads((ROOT / "examples/m5_shared_bindings.json").read_bytes())
        call = next(line for line in source.splitlines() if line.startswith("let result:"))
        for count in (6, 7):
            calls = [call.replace("result:", f"tmp{i}:") for i in range(count - 1)] + [call]
            module = memory.compile(source.replace(call, "\n".join(calls)))
            if count == 6:
                # Both tasks fit the path limit but together exceed the step budget.
                with self.assertRaisesRegex(ValueError, "schedule budget"):
                    specialize(module, bindings)
            else:
                with self.assertRaisesRegex(ValueError, "path budget"):
                    specialize(module, bindings)


class DynamicSharedTests(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT / "examples/m5_shared_dynamic.ailig").read_text()
        self.bindings = json.loads((ROOT / "examples/m5_shared_dynamic.json").read_bytes())

    def report(self, source):
        from ailig.shared_cir_0_4 import execute
        return execute(memory.compile(source), self.bindings)["execution"]

    def test_dynamic_reference_and_witnesses(self):
        from collections import Counter
        from itertools import combinations
        from ailig.shared_cir_0_4 import execute
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "task.ailig"
            path.write_text(self.source)
            rust = json.loads(subprocess.check_output([BIN, "compile-g-memory-0.4", path], timeout=30))
        self.assertEqual(rust, memory.compile(self.source))
        report = execute(rust, self.bindings)["execution"]
        self.assertEqual([p["schedules"] for p in report["pairs"]], [0, 4, 4, 12])

        def replay(schedule):
            pc, cells, probe, result = [0, 0], [0, 0], [None, None], [None, None]
            for i in schedule:
                if pc[i] == 0:
                    probe[i] = cells[1-i]
                elif pc[i] == 1:
                    if probe[i] != 1:
                        cells[i] = 1
                else:
                    result[i] = cells[1-i]
                pc[i] += 1
            self.assertEqual(pc, [3, 3])
            return tuple(result + cells)

        expected = Counter(replay([int(i in pos) for i in range(6)]) for pos in combinations(range(6), 3))
        self.assertEqual(report["schedules"], sum(expected.values()))
        for outcome in report["outcomes"]:
            key = tuple(outcome["results"] + outcome["cells"])
            self.assertEqual(outcome["count"], expected.pop(key))
            self.assertEqual(key, replay([int(a[-1]) for a in outcome["witness"]["actions"]]))
        self.assertFalse(expected)

    def test_dynamic_initial_and_forwarding(self):
        for cell in self.bindings["cells"]:
            cell["initial"] = 1
        report = self.report(self.source)
        self.assertEqual([p["schedules"] for p in report["pairs"]], [20, 0, 0, 0])
        for cell in self.bindings["cells"]:
            cell["initial"] = 0
        source = self.source.replace("u64.eq", "u64.lt").replace('"order":"seq_cst"', '"order":"release"')
        report = self.report(source)
        self.assertEqual([p["schedules"] for p in report["pairs"]], [20, 0, 0, 0])
        buffered = self.report(self.source.replace('],"order":"seq_cst"', '],"order":"release"'))
        self.assertIn([0, 0], [o["results"] for o in buffered["outcomes"]])
        self.assertTrue(all(o["cells"] != [0, 0] for o in buffered["outcomes"]))

    def test_dynamic_rejects_unbound_native_specialization(self):
        from ailig.shared_cir_0_4 import specialize
        with self.assertRaises(ValueError):
            specialize(memory.compile(self.source), self.bindings)
        self.bindings["schema"] = "ailig.shared-bindings/0.1"
        with self.assertRaisesRegex(ValueError, "runtime value"):
            self.report(self.source)

    def test_dynamic_pair_budget(self):
        call = next(line for line in self.source.splitlines() if line.startswith("let result:"))
        calls = [call.replace("result:", f"temp{i}:") for i in range(4)] + [call]
        with self.assertRaisesRegex(ValueError, "pair budget"):
            self.report(self.source.replace(call, "\n".join(calls)))

    def test_nested_dynamic_reads(self):
        from itertools import combinations
        from collections import Counter
        from ailig.shared_cir_0_4 import execute
        source = (ROOT / "examples/m5_shared_nested.ailig").read_text()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested.ailig"
            path.write_text(source)
            module = json.loads(subprocess.check_output([BIN, "compile-g-memory-0.4", path], timeout=30))
        self.assertEqual(module, memory.compile(source))
        report = execute(module, self.bindings)["execution"]
        self.assertEqual(len(report["pairs"]), 9)
        expected = Counter()
        for positions in combinations(range(8), 4):
            cells, before, probe, result, pc = ([0, 0] for _ in range(5))
            for tick in range(8):
                i = int(tick in positions)
                if pc[i] == 0:
                    before[i] = cells[i]
                elif pc[i] == 1:
                    probe[i] = cells[1-i]
                elif pc[i] == 2:
                    if probe[i] != 1 or before[i] != 0:
                        cells[i] = 1
                else:
                    result[i] = cells[1-i]
                pc[i] += 1
            expected[tuple(result + cells)] += 1
        self.assertEqual(report["schedules"], 70)
        self.assertEqual({tuple(o["results"] + o["cells"]): o["count"] for o in report["outcomes"]}, expected)

    def test_paired_observations(self):
        from collections import Counter
        from itertools import combinations
        from ailig.shared_cir_0_4 import execute
        source = (ROOT / "examples/m5_shared_paired.ailig").read_text()
        for opcode, initial in (("eq", [0, 0]), ("eq", [1, 0]), ("lt", [2**64 - 1, 0])):
            text = source.replace("u64.eq", "u64." + opcode)
            for cell, value in zip(self.bindings["cells"], initial):
                cell["initial"] = value
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "paired.ailig"
                path.write_text(text)
                module = json.loads(subprocess.check_output([BIN, "compile-g-memory-0.4", path], timeout=30))
            self.assertEqual(module, memory.compile(text))
            report = execute(module, self.bindings)["execution"]
            self.assertEqual(report["schedules"], 252)
            self.assertEqual(len(report["pairs"]), 9)

            def replay(schedule):
                cells = initial.copy()
                local, remote, latest, result, pc = ([0, 0] for _ in range(5))
                for i in schedule:
                    if pc[i] == 0:
                        local[i] = cells[i]
                    elif pc[i] == 1:
                        remote[i] = cells[1-i]
                    elif pc[i] == 2:
                        latest[i] = cells[1-i]
                    elif pc[i] == 3:
                        if opcode == "eq":
                            skip = latest[i] == 1 and remote[i] == local[i]
                        else:
                            skip = latest[i] < 1 and remote[i] < local[i]
                        if not skip:
                            cells[i] = 1
                    else:
                        result[i] = cells[1-i]
                    pc[i] += 1
                self.assertEqual(pc, [5, 5])
                return tuple(result + cells)

            expected = Counter(replay([int(i in pos) for i in range(10)]) for pos in combinations(range(10), 5))
            for outcome in report["outcomes"]:
                key = tuple(outcome["results"] + outcome["cells"])
                self.assertEqual(outcome["count"], expected.pop(key))
                self.assertEqual(replay([int(a[-1]) for a in outcome["witness"]["actions"]]), key)
            self.assertFalse(expected)

    def test_paired_guards_reuse_and_expiry(self):
        from ailig.shared_cir_0_4 import _guard_filter
        plan = dict(operations=[dict(id=f"op{i}") for i in range(3)])
        guards = [dict(operands=["op0", "op1"], opcode="u64.lt", expected=True),
                  dict(operands=["op2", "op0"], opcode="u64.eq", expected=True)]
        advance = _guard_filter([(plan, guards), (plan, [])])
        live = advance(0, 0, 4, ())
        self.assertEqual(live, (("op0", 4),))
        self.assertEqual(advance(1, 0, 99, ()), ())
        self.assertIsNone(advance(0, 1, 3, live))
        self.assertEqual(advance(0, 1, 5, live), live)
        self.assertIsNone(advance(0, 2, 5, live))
        self.assertEqual(advance(0, 2, 4, live), ())
