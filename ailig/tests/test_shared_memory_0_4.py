import json
from pathlib import Path
import unittest

from ailig.shared_memory_0_4 import explore, explore_shared, lower_shared

ROOT = Path(__file__).resolve().parents[1]
PAIR = [(ROOT / f"examples/m5_shared_{i}.ailig").read_text(encoding="utf-8") for i in range(2)]
HEADER = """ailig atomic sequence 0.1
profile freestanding
signature (atomic-cell-u64-wb, u64) -> u64
effect synchronization
"""


class SharedMemoryTests(unittest.TestCase):
    def test_store_buffering(self):
        report = explore(PAIR, [0, 0], [1, 1])
        self.assertEqual(report["schedules"], 6)
        self.assertEqual({tuple(o["results"]): o["count"] for o in report["outcomes"]},
                         {(0, 1): 1, (1, 0): 1, (1, 1): 4})
        for o in report["outcomes"]:
            self.assertEqual(o["cells"], [1, 1])
            self.assertEqual(sorted(o["witness"]), [0, 0, 1, 1])
        self.assertEqual(report, explore(PAIR, [0, 0], [1, 1]))

    def test_fetch_wrap_and_cas(self):
        add = HEADER + "atomic fetch-add seq_cst argument"
        top = 2**64 - 1
        rows = explore([add, add], [top], [1, 2])["outcomes"]
        self.assertEqual({tuple(o["results"]) for o in rows}, {(top, 0), (1, top)})
        self.assertTrue(all(o["cells"] == [2] for o in rows))
        cas = HEADER + "atomic load seq_cst\natomic compare-exchange seq_cst previous argument"
        rows = explore([cas, cas], [0], [1, 2])["outcomes"]
        self.assertEqual({(*o["results"], *o["cells"]) for o in rows},
                         {(0, 1, 1), (0, 1, 2), (2, 0, 1), (2, 0, 2)})

    def test_fence_and_scalar(self):
        a = HEADER + "atomic load seq_cst\nscalar u64.add.wrapping argument\natomic fence seq_cst"
        b = HEADER + "atomic load seq_cst"
        self.assertEqual(explore([a, b], [7], [5, 1])["outcomes"][0]["results"], [12, 7])

    def test_invalid_inputs_and_bounds(self):
        for change in ("relaxed", "acquire", "release"):
            with self.assertRaises(ValueError):
                explore([PAIR[0].replace("seq_cst", change), PAIR[1]], [0, 0], [1, 1])
        for source in ("atomic load seq_cst", "ref.load", "atomic store seq_cst argument",
                       "atomic fetch-or seq_cst previous", "atomic load seq_cst\n" * 8,
                       "atomic compare-exchange seq_cst argument argument failure=acquire"):
            with self.assertRaises(ValueError):
                explore([HEADER + source] * 2, [0] if source != "atomic load seq_cst" else [0, 0], [1, 1])
        for cells in ([True, 0], [-1, 0], [2**64, 0], []):
            with self.assertRaises(ValueError):
                explore(PAIR, cells, [1, 1])


class TSOTests(unittest.TestCase):
    def setUp(self):
        self.program = json.loads((ROOT / "examples/m5_shared_tso.json").read_bytes())
        self.a, self.b = [t["operations"] for t in self.program["tasks"]]

    def outcomes(self):
        report = explore_shared(self.program)["exploration"]
        return {tuple(o["results"]) for o in report["outcomes"]}

    def test_buffering(self):
        report = explore_shared(self.program)["exploration"]
        self.assertEqual(report["schedules"], 80)
        self.assertEqual([o["count"] for o in report["outcomes"]], [18, 22, 22, 18])
        self.assertEqual(self.outcomes(), {(0, 0), (0, 1), (1, 0), (1, 1)})
        for ops in (self.a, self.b):
            ops.insert(1, dict(id="sync", op="atomic.fence", order="acq_rel"))
        self.assertEqual(self.outcomes(), {(0, 1), (1, 0), (1, 1)})

    def test_forward_latest_and_drain(self):
        self.a[1]["cell"] = "left"
        self.a.insert(0, dict(id="old", op="atomic.load", cell="left", order="relaxed"))
        self.a.insert(1, dict(id="first", op="atomic.store", cell="left", value="old", order="relaxed"))
        self.assertEqual(self.outcomes(), {(1, 0), (1, 1)})
        for item in explore_shared(self.program)["exploration"]["outcomes"]:
            self.assertEqual(item["cells"], [1, 1])

    def test_sc_equivalence(self):
        for op in self.a + self.b:
            op["order"] = "seq_cst"
        report = explore_shared(self.program)["exploration"]
        sc = explore_shared(dict(self.program, schema="ailig.shared-tasks/0.1"))["exploration"]
        for key in ("schedules", "tasks_sha256"):
            self.assertEqual(report[key], sc[key])
        for result in (report, sc):
            for outcome in result["outcomes"]:
                outcome.pop("witness")
        self.assertEqual(report["outcomes"], sc["outcomes"])

    def test_locked_updates(self):
        self.a[1].update(op="atomic.fetch-add", cell="left", order="relaxed", value="argument")
        self.assertEqual({a for a, _ in self.outcomes()}, {1})
        self.a[1].update(op="atomic.compare-exchange", order="acq_rel", expected="argument",
                         failure_order="acquire")
        self.assertEqual({a for a, _ in self.outcomes()}, {1})
        self.a[1]["failure_order"] = "release"
        with self.assertRaises(ValueError):
            lower_shared(self.program)

    def test_illegal_orders(self):
        for op, order in ((self.a[0], "acquire"), (self.b[1], "release"), (self.a[1], [])):
            original = op["order"]
            op["order"] = order
            with self.assertRaises(ValueError):
                explore_shared(self.program)
            op["order"] = original

    def test_fifo_publication(self):
        # The flag can become visible only after the earlier data write.
        from ailig.shared_memory_0_4 import _transitions
        state = ((0, 0), (0, 0), (None, None), (((0, 9), (1, 1)), ()))
        steps = ([], [dict(opcode="load", cell=1, order="acquire")])
        first = dict(_transitions(state, steps, [0, 0]))
        self.assertEqual(first["step1"][2][1], 0)
        self.assertEqual(first["flush0"][1], (9, 0))
        second = dict(_transitions(first["flush0"], steps, [0, 0]))
        self.assertEqual(second["step1"][2][1], 0)
        self.assertEqual(second["flush0"][1], (9, 1))
        self.assertEqual(dict(_transitions(second["flush0"], steps, [0, 0]))["step1"][2][1], 1)
