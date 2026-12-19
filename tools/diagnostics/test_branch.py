import unittest

from tools.diagnostics.branch import diagnose, explain, REASON
from tools.diagnostics.trial import original, DOCS


class BranchDiagnostic(unittest.TestCase):
    def test_all_duplicate_sites(self):
        error = diagnose(original("G1"))
        self.assertTrue(error.startswith(diagnose(original("G1"), False)))
        self.assertEqual(error.count("both target"), 2)
        self.assertIn("line 7 (larger/entry)", error)
        self.assertIn("line 22 (smaller/entry)", error)

    def test_multi_argument_branch(self):
        self.assertIn("line 42 (path/entry): then and else both target cost.",
                      diagnose(original("G6")))

    def test_valid_retries(self):
        for name in ("G1", "G6"):
            source = (DOCS/"retry"/(name+".ailig")).read_text()
            self.assertIsNone(diagnose(source))
            self.assertEqual(explain(source, REASON), REASON)

    def test_other_diagnostics(self):
        self.assertEqual(explain(original("G1"), "wrong type"), "wrong type")
        self.assertEqual(diagnose("invalid"), diagnose("invalid", False))
