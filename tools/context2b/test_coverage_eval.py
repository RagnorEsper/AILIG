import unittest

from tools.context2b.coverage_eval import SCENARIOS, damaged, recovery


class Coverage(unittest.TestCase):
    def test_minimum_is_explicit(self):
        modules = damaged(5)
        self.assertEqual(len(recovery.combined(modules)), 2)
        self.assertEqual(recovery.combined(modules, min_dependencies=2), modules)
        for bad in (0, -1, True):
            with self.assertRaises(ValueError):
                recovery.combined(modules, min_dependencies=bad)

    def test_coverage(self):
        for i, pair in enumerate(SCENARIOS):
            modules = damaged(i)
            view = recovery.combined(modules, min_dependencies=2)
            self.assertTrue(all(change[0] in view for change in pair))
            self.assertEqual(len(view), 5 if i == 5 else 3)
