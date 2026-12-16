from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from ailig.device_memory_0_4 import execute, run_file
from ailig.shared_memory_0_4 import explore_shared, lower_shared
from ailig.validator import canonical_bytes

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "validator-rs/target/debug" / ("ailig.exe" if os.name == "nt" else "ailig")
DEVICE = json.loads((ROOT / "examples/m5_device_trace.json").read_bytes())
MMU = json.loads((ROOT / "examples/m5_mmu.json").read_bytes())
PAIR = json.loads((ROOT / "examples/m5_shared_tasks.json").read_bytes())


class DeviceTests(unittest.TestCase):
    def compare(self, program, valid=True, command="simulate-device-0.1"):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.json"
            path.write_bytes(program if isinstance(program, bytes) else canonical_bytes(program))
            proc = subprocess.run([BIN, command, path], capture_output=True, timeout=15)
            self.assertNotIn(b"panicked", proc.stderr)
            if valid:
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(run_file(path), json.loads(proc.stdout))
                return json.loads(proc.stdout)
            else:
                self.assertNotEqual(proc.returncode, 0)
                self.assertFalse(proc.stdout)
                with self.assertRaises(ValueError):
                    run_file(path)

    def test_device_trace(self):
        self.compare(DEVICE)
        receipt = execute(DEVICE)
        self.assertEqual(receipt["final"], [42, 65535, 0])
        self.assertEqual([r["value"] for r in receipt["trace"]], [42, 42, 65535, 65535, 7, 0])
        self.assertEqual(receipt, execute(DEVICE))

    def test_widths(self):
        for width in (8, 16, 32, 64):
            p = deepcopy(DEVICE)
            p["profile"] = "freestanding"
            p["registers"] = p["registers"][:1]
            p["operations"] = p["operations"][:2]
            for item in p["registers"] + p["operations"]:
                item["width"] = width
            p["operations"][0]["value"] = 2**width - 1
            self.compare(p)
            if width < 64:
                p["operations"][0]["value"] += 1
                self.compare(p, False)

    def test_invalid_policy_layout_and_access(self):
        for section, index, field, value in (
            ("registers", 0, "width", 24), ("registers", 1, "offset", 5),
            ("registers", 1, "offset", 2), ("registers", 0, "access", "ro"),
            ("registers", 1, "access", "wo"), ("registers", 0, "access", "read-clear"),
            ("operations", 0, "authority", "memory.volatile-read"),
            ("operations", 2, "op", "volatile.write"), ("operations", 0, "value", True),
            ("operations", 5, "offset", 7), ("operations", 5, "width", 16),
            ("operations", 4, "value", 0), ("operations", 0, "value", -1),
        ):
            p = deepcopy(DEVICE)
            p[section][index][field] = value
            self.compare(p, False)
        for patch in ({"profile": "pure"}, {"profile": "hosted"}, {"effects": ["memory"]},
                      {"operations": DEVICE["operations"] * 171}, {"registers": []}):
            self.compare({**DEVICE, **patch}, False)
        self.compare(b'{"profile":"pure",' + canonical_bytes(DEVICE)[1:], False)

    def test_shared_projection_and_scope(self):
        self.assertEqual(lower_shared(PAIR), [(ROOT / f"examples/m5_shared_{i}.ailig").read_text()
                                              for i in range(2)])
        self.assertEqual(explore_shared(PAIR)["exploration"]["schedules"], 6)
        for patch in ({"cell": "missing"}, {"op": "ref.load"}, {"order": "relaxed"},
                      {"op": "mem.free"}, {"value": "observe"}, {"value": "argument\natomic fence seq_cst"}):
            p = deepcopy(PAIR)
            p["tasks"][0]["operations"][0].update(patch)
            with self.assertRaises(ValueError):
                lower_shared(p)
        p = deepcopy(PAIR)
        p["cells"][1]["name"] = "left"
        with self.assertRaises(ValueError):
            lower_shared(p)

    def mmu(self, operations, valid=True):
        return self.compare(dict(MMU, operations=operations), valid, "simulate-mmu-0.1")

    def test_mmu_faults_and_translation_cache(self):
        result = self.mmu(MMU["operations"])
        trace = result["trace"]
        faults = [s for s in trace if "fault" in s]
        self.assertEqual([s["fault"] for s in faults], ["privilege", "read-only", "no-execute", "unmapped"])
        self.assertEqual([s["token"] for s in faults], [1, 2, 3, 4])
        self.assertEqual(result["faults"], 4)
        self.assertTrue(all(s["mode"] == "supervisor" for s in faults))
        self.assertEqual([s["value"] for s in trace if s["op"] in ("read", "fetch") and "fault" not in s],
                         [42, 42, 42, 0])
        self.assertEqual([s["hit"] for s in trace if "hit" in s],
                         [False, True, False, True, True, True, False, False, False, True])

    def test_mmu_permission_matrix(self):
        for rights in ("r", "rw", "rx"):
            for user in (False, True):
                for op in ("read", "write", "fetch"):
                    setup = [dict(op="map", page=255, frame=15, rights=rights, user=user),
                             dict(op="invalidate", page=255), dict(op="enter")]
                    access = dict(op=op, address=2**20 - 1)
                    if op == "write":
                        access["value"] = 255
                    allowed = user and (op == "read" or (op == "write" and rights == "rw")
                                        or (op == "fetch" and rights == "rx"))
                    tail = [] if allowed else [dict(op="resume", token=1)]
                    receipt = self.mmu(setup + [access] + tail + [dict(op="leave")])
                    self.assertEqual(receipt["faults"], int(not allowed))
                    self.assertEqual(receipt["trace"][3]["mode"], "user" if allowed else "supervisor")

    def test_mmu_unfinished_and_illegal_transitions(self):
        ops = MMU["operations"]
        for index in (1, 6, 7, 11, 14, 15, 17, 19, 23, 24, 27):
            with self.subTest(removed=index):
                self.mmu(ops[:index] + ops[index+1:], False)
        for action in (ops[0], ops[1], ops[5], dict(op="unmap", page=1),
                       dict(op="resume", token=1), dict(op="enter")):
            self.mmu(ops[:4] + [action, dict(op="leave")], False)
        for action in (ops[0], dict(ops[0], page=2), dict(op="invalidate", page=1),
                       dict(op="resume", token=1), dict(op="read", address=0)):
            self.mmu(ops[:2] + [action], False)
        self.mmu(ops[:5] + [dict(op="enter"), dict(op="leave")], False)
        self.mmu(ops[:5] + [dict(op="resume", token=2), dict(op="leave")], False)
        self.mmu(ops[:1], False)

    def test_mmu_bounds_and_policy(self):
        ops = MMU["operations"]
        for patch in ({"frame": 16}, {"page": 256}, {"rights": "rwx"}, {"rights": "wx"},
                      {"user": 1}, {"frame": True}, {"extra": 0}):
            self.mmu([dict(ops[0], **patch)] + ops[1:3], False)
        for patch in ({"address": -1}, {"address": 2**20}, {"value": True}, {"value": 256}):
            self.mmu(ops[:2] + [dict(ops[2], **patch)], False)
        for patch in ({"profile": "hosted"}, {"effects": ["memory"]}, {"operations": []},
                      {"operations": [dict(op="enter"), dict(op="leave")] * 2049}):
            self.compare(dict(MMU, **patch), False, "simulate-mmu-0.1")

    def test_mmu_physical_frame_persistence(self):
        ops = MMU["operations"]
        remap = ops[:3] + [dict(op="unmap", page=1), ops[1], dict(ops[0], page=0),
                           dict(op="invalidate", page=0), dict(op="read", address=1)]
        result = self.mmu(remap)
        self.assertEqual(result["trace"][-1]["value"], 42)
        self.assertEqual(result["memory_sha256"], self.mmu(ops[:3])["memory_sha256"])
        cleared = self.mmu(remap + [dict(op="write", address=1, value=0)])
        self.assertEqual(cleared["memory_sha256"], self.mmu(ops[:2])["memory_sha256"])
