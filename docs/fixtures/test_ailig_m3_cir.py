"""Exercise M3 plan checks with CIR produced by the existing AILIG-G compiler."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ailig.g_profile_0_4 import compile as compile_g_profile
from ailig.g_profile_0_4 import source_map
from check_ailig_m3_manifest import check as check_manifest
from check_ailig_m3_plan import check_linked_cir


SOURCE = """ailig 0.4
module m3.fixture
profile freestanding
fn helper(a:u8,b:u8) -> u8
  block entry(a:u8,b:u8)
    let wrapped:u8 = u8.add.wrapping a b
    let capped:u8 = u8.add.saturating wrapped b
    return capped
end
export fn main(a:u8,b:u8) -> u8
  block entry(a:u8,b:u8)
    let sum:u8 = u8.add.checked a b
    let value:u8 = call helper sum b
    return value
end
"""
RULES = (
    ("helper:entry:wrapped", "integer-add-truncate"),
    ("helper:entry:capped", "integer-add-clamp"),
    ("main:entry:sum", "integer-add-with-overflow-trap"),
    ("main:entry:value", "direct-ailig-call"),
)

TABLE_SOURCE = """ailig 0.4
module m3.dispatch
profile freestanding
export fn choose(index:u32,value:u64) -> u64
  block entry(index:u32,value:u64)
    let answer:u64 = call.table first,second index value
    return answer
end
fn first(value:u64) -> u64
  block entry(value:u64)
    return value
end
fn second(value:u64) -> u64
  block entry(value:u64)
    return value
end
"""


class TablePlanTests(unittest.TestCase):
    def setUp(self):
        _, _, self.linked = compile_g_profile(TABLE_SOURCE)
        op = self.linked["bodies"][0]["blocks"][0]["operations"][0]
        self.assertEqual(op["callees"], ["first", "second"])
        self.plan = [{
            "site": "choose:entry:answer",
            "rule": "closed-table-call-with-bounds-trap",
            "operation": deepcopy(op),
        }]

    def test_accepts_closed_table_from_compiled_cir(self):
        check_linked_cir(self.linked, self.plan, terminal_traps=True)

    def test_rejects_reordered_table_in_plan(self):
        self.plan[0]["operation"]["callees"].reverse()
        with self.assertRaisesRegex(ValueError, "operation differs from CIR"):
            check_linked_cir(self.linked, self.plan, terminal_traps=True)

    def test_rejects_table_without_terminal_bounds_failure(self):
        with self.assertRaisesRegex(ValueError, "terminal trap configuration required"):
            check_linked_cir(self.linked, self.plan, terminal_traps=False)


class LinkedCirPlanTests(unittest.TestCase):
    def setUp(self):
        _, _, self.linked = compile_g_profile(SOURCE)
        operations = [
            op for body in self.linked["bodies"]
            for block in body["blocks"]
            for op in block["operations"]
        ]
        self.plan = [
            {"site": site, "rule": rule, "operation": deepcopy(op)}
            for (site, rule), op in zip(RULES, operations, strict=True)
        ]

    def test_accepts_compiled_cir(self):
        check_linked_cir(self.linked, self.plan, terminal_traps=True)

    def test_rejects_mutated_call_target(self):
        self.plan[-1]["operation"]["callee"] = "main"
        with self.assertRaisesRegex(ValueError, "operation differs from CIR"):
            check_linked_cir(self.linked, self.plan, terminal_traps=True)

    def test_rejects_drift_in_checked_rule(self):
        self.plan[2]["rule"] = "integer-add-truncate"
        with self.assertRaisesRegex(ValueError, "incorrect lowering rule"):
            check_linked_cir(self.linked, self.plan, terminal_traps=True)

    def test_rejects_real_cir_opcode_outside_fixture(self):
        source = SOURCE.replace("u8.add.wrapping", "u8.sub.wrapping")
        _, _, linked = compile_g_profile(source)
        with self.assertRaisesRegex(ValueError, "unsupported CIR operation"):
            check_linked_cir(linked, self.plan, terminal_traps=True)

    def test_rejects_other_profile(self):
        _, _, linked = compile_g_profile(SOURCE.replace("profile freestanding", "profile pure"))
        with self.assertRaisesRegex(ValueError, "requires freestanding"):
            check_linked_cir(linked, self.plan, terminal_traps=True)

    def test_rejects_valid_source_map_for_another_linked_module(self):
        other = SOURCE.replace("module m3.fixture", "module m3.other")
        mapping = source_map(other, "other.ailig")
        with self.assertRaisesRegex(ValueError, "another linked module"):
            check_linked_cir(
                self.linked, self.plan, terminal_traps=True, source=other, source_map=mapping
            )

    def test_manifest_binds_compiled_cir_plan_and_source_map(self):
        mapping = source_map(SOURCE, "fixture.ailig")
        check_linked_cir(
            self.linked, self.plan, terminal_traps=True, source=SOURCE, source_map=mapping
        )

        def wire(value):
            return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")

        target_abi = Path(__file__).with_name("ailig_m3_target_abi_0_1.json").read_bytes()
        config = json.loads(target_abi)
        self.assertEqual(config["schema"], "ailig.m3-target-abi/0.1")
        self.assertEqual(config["target"], "x86_64-unknown-none")
        self.assertEqual(config["profile"], self.linked["interface"]["profile"])
        self.assertEqual(config["failure"]["mode"], "terminal")
        with TemporaryDirectory() as directory:
            artifacts = {
                "cir": wire(self.linked),
                "lowering_plan": wire(self.plan),
                "source_map": wire(mapping),
                "target_abi": target_abi,
                "toolchain": b"fixture toolchain descriptor",
            }
            paths = {name: Path(directory) / name for name in artifacts}
            for name, data in artifacts.items():
                paths[name].write_bytes(data)
            manifest = wire({
                "schema": "ailig.m3-lowering/0.1",
                "target": config["target"],
                "profile": config["profile"],
                "stage": "planned",
                "inputs": {name: sha256(data).hexdigest() for name, data in artifacts.items()},
            })
            self.assertEqual(check_manifest(manifest, paths), sha256(manifest).hexdigest())
            paths["source_map"].write_bytes(wire(source_map(SOURCE, "different.ailig")))
            with self.assertRaisesRegex(ValueError, "digest mismatch: source_map"):
                check_manifest(manifest, paths)


if __name__ == "__main__":
    unittest.main()
