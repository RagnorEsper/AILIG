from pathlib import Path
import unittest

from ailig.shared_memory_0_4 import explore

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
