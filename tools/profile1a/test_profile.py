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

    def test_reuse_controls(self):
        from tools.profile1a.reuse import audit
        for field in ("samples", "outcomes_sha256", "clock"):
            report = read(DATA / "reuse-linux.json")
            row = report["results"]["expr"]["1"]
            if field == "samples":
                row["samples"].pop()
            elif field == "clock":
                row["samples"][0]["6"]["wall_ns"] = True
            else:
                row[field] = "0" * 64
            with self.assertRaises(ValueError):
                audit(report)

    def test_repeated_output_must_match_every_call(self):
        from unittest.mock import patch
        from tools.profile1a.reuse import measure
        with patch("tools.profile1a.reuse.subprocess.run") as run:
            run.return_value.stdout = b"ok\n" * 5 + b"changed\n"
            with self.assertRaises(ValueError):
                measure("helper", ["bin"], 6, b"ok\n")
