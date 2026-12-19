import unittest

from tools.context2b.pairs import PAIRS, ROOT, combined, correct, prompt, select, target


class PairedRepairs(unittest.TestCase):
    def test_unprobed_module_is_retained(self):
        modules = combined(PAIRS[0])
        modules["extension"] = "unprobed"
        self.assertEqual(set(select(modules)), {ROOT, "bank.index", "extension"})

    def test_retry_restores_all_modules(self):
        for pair in PAIRS:
            full = prompt(pair, "full")
            self.assertLess(len(prompt(pair, "selected")), len(full))
            self.assertTrue(prompt(pair, "selected", "failed").startswith(full))
            a, b = map(target, pair)
            self.assertTrue(correct(pair, b+"\n"+a))
            self.assertFalse(correct(pair, a+"\n"+a))
            self.assertFalse(correct(pair, a+"\n"+b+"\nextra"))
