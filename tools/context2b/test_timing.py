import json
import unittest
from collections import Counter

from tools.context2b.timing import ARMS, OUT, SCENARIOS, schedule, summarize


class Timing(unittest.TestCase):
    def test_schedule(self):
        for seed in range(10):
            order = list(schedule(seed))
            self.assertEqual(len(order), 2*len(SCENARIOS))
            self.assertEqual(len(set(order)), len(order))
            self.assertEqual(Counter(a for _, a in order[::2]), dict.fromkeys(ARMS, 3))
            for (i, a), (j, b) in zip(order[::2], order[1::2]):
                self.assertEqual(i, j)
                self.assertNotEqual(a, b)

    def test_reject_missing_pair(self):
        data = json.loads(OUT.read_text())
        data["records"].pop()
        with self.assertRaisesRegex(ValueError, "missing trials"):
            summarize(data)

    def test_source_invalidation(self):
        from tools.context2b.rfc import _passes, baseline, damaged, NAMES
        _passes.cache_clear()
        name = NAMES[0]
        self.assertTrue(_passes(name, baseline()[name]))
        self.assertFalse(_passes(name, damaged(0)[name]))
        self.assertTrue(_passes(name, baseline()[name]))
        self.assertEqual(_passes.cache_info().hits, 1)
        self.assertFalse(_passes("unknown", baseline()[name]))
        _passes.cache_clear()

    def test_reuse_preserves_requests(self):
        from tools.context2b.timing import measure_reuse
        samples = measure_reuse(json.loads(OUT.read_text()))
        saved = json.loads(OUT.with_name("reuse.json").read_text())
        self.assertEqual(len(samples), 12)
        for now, previous in zip(samples, saved, strict=True):
            self.assertGreater(previous.pop("prep_ns"), 0)
            now.pop("prep_ns")
            self.assertEqual(now, previous)
