import unittest

from tools.fused.export import revision
from tools.fused.replay import MAX, NAMES, edit, order, reserved, unit


class Maintenance(unittest.TestCase):
    def test_witnesses(self):
        tests = reserved()
        self.assertEqual(sorted(order()), list(range(100)))
        self.assertEqual(len(tests), 100)
        for code, cases in zip(order(), tests, strict=True):
            self.assertEqual(cases[0][0][0], code)
            self.assertNotEqual(cases[0][1], MAX)

    def test_revisions(self):
        for n in (0, 1, 19, 50, 99, 100):
            state = revision(n)
            self.assertEqual(len(state), 11)
            for i, name in enumerate(NAMES):
                self.assertEqual(state[name], unit(i, n//10 + int(i < n%10)))
        for invalid in (-1, 101):
            with self.assertRaises(ValueError):
                revision(invalid)

    def test_wrong_module_and_reapplication(self):
        change = edit(unit(0, 0), unit(0, 1))
        for src in (unit(1, 0), unit(0, 1)):
            with self.assertRaises(ValueError):
                change.apply(src)
        with self.assertRaises(ValueError):
            change.apply(unit(0, 2), undo=True)
