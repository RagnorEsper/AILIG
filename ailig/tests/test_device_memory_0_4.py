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
PAIR = json.loads((ROOT / "examples/m5_shared_tasks.json").read_bytes())


class DeviceTests(unittest.TestCase):
    def compare(self, program, valid=True):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.json"
            path.write_bytes(program if isinstance(program, bytes) else canonical_bytes(program))
            proc = subprocess.run([BIN, "simulate-device-0.1", path], capture_output=True, timeout=15)
            self.assertNotIn(b"panicked", proc.stderr)
            if valid:
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(run_file(path), json.loads(proc.stdout))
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
