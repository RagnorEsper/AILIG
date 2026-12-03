from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ailig.structural_fuzz_gate import (
    BASE_SEED,
    CASES_PER_SHARD,
    SEED_STRIDE,
    SHARDS,
    build_structural_fuzz_gate,
)


class StructuralFuzzGateTests(unittest.TestCase):
    def _report(self, seed: int) -> dict:
        return {
            "schema": "ailig.structural-fuzz/0.1",
            "seed": seed,
            "cases": CASES_PER_SHARD,
            "valid_expected": 800,
            "invalid_expected": 200,
            "categories": {
                "valid-ordered": 400,
                "valid-shuffled": 400,
                "overflow": 40,
                "cycle": 40,
                "missing-source": 40,
                "type-mismatch": 40,
                "invalid-bool": 40,
            },
            "operations": {
                "const.int": 1200,
                "const.bool": 200,
                "arith.add": 300,
                "arith.sub": 300,
                "arith.mul": 300,
                "cmp.eq": 200,
                "cmp.lt": 200,
                "value.select": 400,
                "result.return": 1000,
            },
            "max_operations": 20,
            "disagreements": [],
            "expectation_failures": [],
            "passed": True,
        }

    def _write_campaign(self, root: Path) -> None:
        for shard in range(SHARDS):
            seed = BASE_SEED + shard * SEED_STRIDE
            (root / f"shard-{shard}.json").write_text(
                json.dumps(self._report(seed)), encoding="utf-8"
            )

    def test_builds_canonical_gate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_campaign(root)
            gate = build_structural_fuzz_gate(root)
        self.assertTrue(gate["passed"])
        self.assertEqual(5000, gate["cases"])
        self.assertEqual(4000, gate["valid_expected"])
        self.assertEqual(1000, gate["invalid_expected"])
        self.assertEqual(SHARDS, len(gate["evidence"]))
        self.assertEqual(64, len(gate["gate_sha256"]))

    def test_rejects_missing_duplicate_or_failed_shards(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_campaign(root)
            (root / "shard-4.json").unlink()
            with self.assertRaisesRegex(ValueError, "expected exactly"):
                build_structural_fuzz_gate(root)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_campaign(root)
            report = self._report(BASE_SEED)
            (root / "shard-4.json").write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate seed"):
                build_structural_fuzz_gate(root)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_campaign(root)
            path = root / "shard-2.json"
            report = json.loads(path.read_text(encoding="utf-8"))
            report["passed"] = False
            path.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "did not pass"):
                build_structural_fuzz_gate(root)


if __name__ == "__main__":
    unittest.main()
