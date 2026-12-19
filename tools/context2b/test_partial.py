import unittest

from tools.context2b.partial import SCENARIOS, combined, damaged, prompt, recovery, restore


class PartialCoverage(unittest.TestCase):
    def test_additional_dependency(self):
        for i in range(len(SCENARIOS)):
            modules = damaged(i)
            initial = recovery.recover(modules)[1]
            expanded = combined(modules)
            self.assertLess(set(initial), set(expanded))
            self.assertEqual(len(expanded), 3)
            self.assertTrue(prompt(i, "early", "MORE").startswith(prompt(i, "full")))
            with self.assertRaises(ValueError):
                restore(i, "MORE")

    def test_unknown_or_inconclusive(self):
        modules = recovery.baseline()
        self.assertEqual(combined(modules), modules)
        modules["unknown"] = "unprobed"
        self.assertIn("unknown", combined(modules))
