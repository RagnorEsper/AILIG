from copy import deepcopy
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from ailig.device_memory_0_4 import run_file
from ailig.tests.test_device_memory_0_4 import BIN, ROOT
from ailig.validator import canonical_bytes

PROGRAM = json.loads((ROOT / "examples/m5_dma_trace.json").read_bytes())
IRQ = json.loads((ROOT / "examples/m5_dma_irq.json").read_bytes())
QUEUES = json.loads((ROOT / "examples/m5_dma_queues.json").read_bytes())


class DMATests(unittest.TestCase):
    def compare(self, program, valid=True):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.json"
            path.write_bytes(canonical_bytes(program))
            command = "simulate-dma-irq-0.1" if "timeline" in program else "simulate-dma-0.1"
            if "queues" in program:
                command = "simulate-dma-queues-0.1"
            proc = subprocess.run([BIN, command, path], capture_output=True, timeout=10)
            self.assertNotIn(b"panicked", proc.stderr)
            if valid:
                self.assertEqual(proc.returncode, 0, proc.stderr)
                result = run_file(path)
                self.assertEqual(result, json.loads(proc.stdout))
                return result
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(proc.stdout)
            with self.assertRaises(ValueError):
                run_file(path)

    def test_two_cycles(self):
        for coherent in (True, False):
            p = deepcopy(PROGRAM)
            p["coherent"] = coherent
            if coherent:
                p["operations"] = [s for s in p["operations"] if s["op"] not in ("clean", "invalidate")]
            result = self.compare(p)
            self.assertEqual(result["cycles"], 2)
            self.assertEqual(result["final"], [233, 3] + [0] * 6)
            self.assertEqual([s["value"] for s in result["trace"] if s["op"].endswith(".read")],
                             [42, 1000, 43, 1001])

    def test_access_width_and_direction(self):
        for width in (8, 16, 32, 64):
            for direction in ("to-device", "from-device"):
                p = deepcopy(PROGRAM)
                p.update(direction=direction, profile="systems")
                skip = "device.read" if direction == "from-device" else "device.write"
                p["operations"] = [s for s in p["operations"] if s["op"] != skip]
                for s in p["operations"]:
                    if "width" in s:
                        s.update(width=width, offset=8 - width // 8)
                    if "value" in s:
                        s["value"] = 2**width - 1
                self.assertEqual(self.compare(p)["trace"][-1]["value"], 2**width - 1)

    def test_missing_transitions_stale_epochs_and_interleaving(self):
        for pos in (1, 2, 5, 6, 7, 16):
            p = deepcopy(PROGRAM)
            p["operations"].pop(pos)
            self.compare(p, False)
        for pos, field, value in ((3, "op", "cpu.read"), (4, "offset", 1), (4, "offset", 8),
                                  (4, "width", 24), (4, "value", 65536), (3, "epoch", True),
                                  (14, "epoch", 0), (3, "value", 0), (0, "op", "device.write")):
            p = deepcopy(PROGRAM)
            p["operations"][pos][field] = value
            self.compare(p, False)
        for patch in ({"profile": "pure"}, {"effects": ["memory"]}, {"coherent": 1},
                      {"initial": [0] * 4097}, {"initial": [256]}, {"direction": "from-device"},
                      {"direction": "to-device"}, {"operations": PROGRAM["operations"][:6]},
                      {"operations": PROGRAM["operations"] * 60}):
            self.compare({**PROGRAM, **patch}, False)

    def test_irq_masked_pending(self):
        result = self.compare(IRQ)
        self.assertEqual(result["delivered"], 2)
        self.assertEqual(result["dma_receipt_sha256"], self.compare(PROGRAM)["receipt_sha256"])
        self.assertTrue(result["trace"][7]["masked"])
        self.assertEqual([e["irq"] for e in result["trace"][5:12]],
                         ["scheduled", "scheduled", "pending", "pending", "active", "acknowledged", "idle"])

    def test_irq_virtual_clock(self):
        p = deepcopy(IRQ)
        p["timeline"][7:8] = [dict(op="wait", ticks=n) for n in (2, 1 << 31, 1 << 31)]
        result = self.compare(p)
        self.assertEqual(result["trace"][7]["irq"], "scheduled")
        self.assertEqual(result["trace"][-1]["tick"], (1 << 32) + 5)

    def test_irq_invalid_transitions(self):
        for i in (7, 8, 9, 10, 11, -1):
            for count in (0, 2):
                if i == 7 and count == 2:
                    continue
                p = deepcopy(IRQ)
                t = p["timeline"]
                action = t.pop(i)
                if count:
                    pos = len(t) if i == -1 else i
                    t[pos:pos] = [action] * count
                self.compare(p, False)
        for i, patch in ((7, {"ticks": 2}), (9, {"vector": 41}), (10, {"epoch": True}),
                         (11, {"epoch": 1}), (6, {"extra": 1}), (-6, {"epoch": 0})):
            p = deepcopy(IRQ)
            p["timeline"][i].update(patch)
            self.compare(p, False)

    def test_irq_contract(self):
        for patch in ({"latency": 0}, {"latency": 65536}, {"vector": 31}, {"vector": 256},
                      {"timeline": [{"op": "advance"}] * 8193}, {"dma": dict(PROGRAM, effects=[])}):
            self.compare(dict(IRQ, **patch), False)

    def test_shared_clock_and_mask(self):
        r = self.compare(QUEUES)
        self.assertEqual([(e["vector"], e["tick"]) for e in r["deliveries"]],
                         [(41, 2), (40, 2), (40, 4), (41, 4)])
        p = deepcopy(QUEUES)
        p["queues"].reverse()
        p["queues"][0]["dma"]["operations"][13]["value"] = 77
        self.assertEqual([q["final"][:2] for q in self.compare(p)["queues"]], [[233, 3], [77, 0]])

    def test_queue_priority_and_tie(self):
        p = deepcopy(QUEUES)
        t = p["timeline"]
        i = next(i for i, a in enumerate(t) if a["op"] == "deliver")
        t[i:i+6] = t[i+3:i+6] + t[i:i+3]
        self.compare(p, False)
        p["queues"][0]["priority"] = 1
        self.assertEqual(self.compare(p)["deliveries"][0]["vector"], 40)

    def test_queue_no_nested_service(self):
        p = deepcopy(QUEUES)
        t = p["timeline"]
        i = next(i for i, a in enumerate(t) if a["op"] == "deliver")
        t.insert(i+1, t.pop(i+3))
        self.compare(p, False)

    def test_queue_contract(self):
        for patch in ({"vector": 41}, {"priority": -1}, {"priority": True}, {"priority": 256},
                      {"latency": 3}, {"dma": None}):
            p = deepcopy(QUEUES)
            p["queues"][0].update(patch)
            self.compare(p, False)
        for action in (dict(op="advance", vector=42), dict(op="wait", vector=40, ticks=1),
                       dict(op="advance", vector=40, epoch=0), None):
            self.compare(dict(QUEUES, timeline=[action] + QUEUES["timeline"]), False)
        for qs in ([], QUEUES["queues"] * 5):
            self.compare(dict(QUEUES, queues=qs), False)
