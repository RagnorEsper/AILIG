"""Negative controls for the archived acceptance audit."""
import unittest

from tools.review import ROOT, check_record, read


class ReviewNegativeTests(unittest.TestCase):
    def record(self, index):
        return read(ROOT / f"docs/AILIG_M{index}_ACCEPTANCE.json")

    def test_wrong_source_and_missing_test(self):
        record = self.record(2)
        record["workflow_evidence"][0]["head_revision"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "workflow revision"):
            check_record(2, record)
        record = self.record(2)
        record["criteria"][0]["tests"][0] = "ailig/tests/missing-evidence.py"
        with self.assertRaisesRegex(ValueError, "missing local"):
            check_record(2, record)

    def test_duplicate_workflows_and_missing_witness(self):
        record = self.record(6)
        record["workflows"][0] = record["workflows"][1]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            check_record(6, record)
        record = self.record(7)
        next(iter(record["witnesses"].values()))[0] = "test_missing"
        with self.assertRaisesRegex(ValueError, "M7 test"):
            check_record(7, record)

    def test_different_installation_and_false_release_flag(self):
        record = self.record(8)
        record["installed"]["revision"] = "0" * 40
        with self.assertRaisesRegex(ValueError, "installed"):
            check_record(8, record)
        record = self.record(9)
        record["release_ready"] = 0
        with self.assertRaisesRegex(ValueError, "archived"):
            check_record(9, record)
