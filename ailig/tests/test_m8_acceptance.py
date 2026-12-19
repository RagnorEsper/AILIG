"""Expose the audit and repair checks to the regular conformance shards."""
import json
import unittest
from pathlib import Path

from tools.m8.acceptance import verify
from tools.m8 import test_projection, test_repairs


class Diagnostics(test_projection.Diagnostics):
    pass


class Projection(test_projection.Projection):
    pass


class RepairConformance(test_repairs.RepairConformance):
    pass


class AcceptanceRecord(unittest.TestCase):
    def test_record_and_tampering(self):
        root = Path(__file__).resolve().parents[2]
        record = json.loads((root / "docs/AILIG_M8_ACCEPTANCE.json").read_bytes())
        self.assertEqual(record["promotion_state"], "blocked")
        self.assertEqual(len({run["id"] for run in record["workflows"]}), 9)
        self.assertTrue(all(run["conclusion"] == "success" for run in record["workflows"]))
        result = record["installed"]
        verify(result, record)
        self.assertEqual(len(result["repairs"]), 7)
        for key in ("revision", "projection", "edit", "move", "rollback"):
            with self.assertRaises(ValueError):
                verify(dict(result, **{key: "changed"}), record)
