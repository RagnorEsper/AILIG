import json
import unittest
from collections import Counter

from tools.context2b.holdout import ARMS, OUT, draw, jobs, prompt
from tools.context2b.replay_holdout import audit


class Holdout(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(OUT.read_text())

    def test_balance(self):
        seed = self.data["seed"]
        self.assertEqual(len(set(draw(seed))), 6)
        for i, pair in enumerate(draw(seed)):
            arms = [a for k, p, a in jobs(seed) if k == i and pair == p]
            self.assertEqual(Counter(arms), Counter(ARMS))
            self.assertTrue(prompt(pair, "guarded", "MORE").startswith(prompt(pair, "full")))

    def test_swapped_records(self):
        rows = self.data["records"]
        rows[0], rows[1] = rows[1], rows[0]
        with self.assertRaisesRegex(ValueError, "request drift"):
            audit(self.data)

    def test_invalid_usage(self):
        self.data["records"][0][0]["usage"]["input_tokens"] = -1
        with self.assertRaisesRegex(ValueError, "invalid usage"):
            audit(self.data)
