import tempfile
import unittest
from pathlib import Path

from tools.m9.evidence import read
from tools.profile1a.probe import instrument
from tools.profile1a.run import PHASES, split
from tools.profile1a.verify import DATA, verify


class PhaseTests(unittest.TestCase):
    def test_exclusive_intervals(self):
        raw = dict.fromkeys(PHASES, 2)
        raw["trace"] = 1
        result = split(raw, 32)
        self.assertEqual(result["execute"], 1)
        self.assertEqual(sum(result.values()), 32)
        for wrong in (dict(raw, trace=3), dict(raw, read=True), {}, dict(raw, extra=4)):
            with self.assertRaises(ValueError):
                split(wrong, 32)
        with self.assertRaises(ValueError):
            split(raw, 1)

    def test_changed_samples(self):
        report = read(DATA / "phases-linux.json")
        rows = report["results"]["store"]["128"]["samples"]
        rows[0]["probe"]["phases_ns"]["read"] += 1
        with self.assertRaises(ValueError):
            verify(report, "probe", 7)
        rows.pop(0)
        with self.assertRaises(ValueError):
            verify(report, "probe", 7)

    def test_unknown_source_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "lib.rs").write_text("mod changed;")
            with self.assertRaises(ValueError):
                instrument(path)
