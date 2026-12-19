import unittest
from tools.clarify.trial import MAX, PROBE, decide, expected, trial


class DecisionTests(unittest.TestCase):
    def test_no_evidence(self):
        self.assertEqual(decide([]), ("ask_output", PROBE))

    def test_alias_requires_location(self):
        row = [*PROBE, expected(36, *PROBE)]
        self.assertEqual(decide([row, row]), ("ask_module", ["fused.unit3", "fused.unit6"]))
        self.assertEqual(decide([row], 6), ("identified", 69))
        self.assertEqual(decide([row], 0), ("conflict", None))

    def test_inconsistent_examples(self):
        rows = [(0, 0, 0, 0), (0, 0, 0, MAX)]
        for examples in (rows, rows[::-1]):
            self.assertEqual(decide(examples), ("conflict", None))

    def test_invalid_fields(self):
        for value in (-1, True, MAX+1, 1.0, "0"):
            with self.assertRaises(ValueError):
                decide([(0, 0, 0, value)])
            with self.assertRaises(ValueError):
                decide([], value)

    def test_coverage(self):
        report, cases = trial()
        self.assertEqual(report["decisions"], dict(ask_output=100, ask_module=8,
                                                   identified=100, conflict=100))
        self.assertEqual(len(cases), 328)
