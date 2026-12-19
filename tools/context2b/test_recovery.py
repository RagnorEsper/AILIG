import unittest

from tools.context2b.pairs import combined
from tools.context2b.recovery import (
    FAULTS, ROOT, baseline, damaged, prompt, recover, restore,
)


class Recovery(unittest.TestCase):
    def test_initial(self):
        stage, view = recover(combined((1, 2)))
        self.assertEqual(stage, "initial")
        self.assertEqual(set(view), {ROOT, "bank.index", "bank.guard"})

    def test_expansion_and_retry(self):
        for i, (name, var, good, bad) in enumerate(FAULTS):
            with self.subTest(index=i):
                stage, view = recover(damaged(i))
                self.assertEqual(stage, "boundary")
                self.assertEqual(set(view), {ROOT, name})
                self.assertTrue(prompt(i, "selected", "retry").startswith(prompt(i, "full")))
                self.assertEqual(restore(i, f"{name} {var} {good}"), baseline())
                with self.assertRaises(ValueError):
                    restore(i, f"{name} {var} {bad}")

    def test_inconclusive_falls_back_to_all_sources(self):
        modules = baseline()
        modules["bank.quota"] = modules["bank.quota"].replace("4294967295", "2147483647")
        self.assertNotEqual(modules, baseline())
        self.assertEqual(recover(modules), ("full", modules))
