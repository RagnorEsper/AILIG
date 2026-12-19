from copy import deepcopy
import json
import unittest

from tools.clarify_live.pilot import OUT, checked, expected, PAIRS, PROBE
from tools.clarify_live.verify import score


class PilotTests(unittest.TestCase):
    def test_key(self):
        tasks = checked()
        self.assertEqual(len({t["prompt"] for t in tasks}), 30)
        for task in tasks:
            codes = task["codes"]
            self.assertEqual(len(set(codes)), 6)
            valid = [i for i in codes if all(expected(i, *r[:3]) == r[3] for r in task["rows"])]
            if not valid:
                answer = "NONE"
            elif len(valid) == 1:
                answer = f"{valid[0]:02d}"
            elif tuple(sorted(valid)) in PAIRS:
                answer = "MODULE"
            else:
                self.assertGreater(len({expected(i, *PROBE) for i in valid}), 1)
                answer = "OUTPUT"
            self.assertEqual(answer, task["answer"])

    def test_report(self):
        rows = [json.loads(line) for line in (OUT/"sessions.jsonl").read_text().splitlines()]
        self.assertEqual(score(rows), json.loads((OUT/"report.json").read_text()))
        for field in ("session", "prompt", "index"):
            broken = deepcopy(rows)
            broken[1][field] = broken[0][field]
            with self.assertRaises(ValueError):
                score(broken)
        with self.assertRaises(ValueError):
            score(rows[:-1])
