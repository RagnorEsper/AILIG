from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from ailig.pure_fuzz_gate import (
    DEFAULT_BASE_SEED,
    build_gate_report,
    load_reports,
    shard_seed,
)
from ailig.validator import canonical_hash


class PureFuzzGateTests(unittest.TestCase):
    def _report(self, index: int, cases: int = 1000) -> dict:
        valid = cases * 4 // 5
        return {
            "schema": "ailig.pure-fuzz/0.1",
            "seed": shard_seed(index),
            "cases": cases,
            "valid_expected": valid,
            "overflow_expected": cases - valid,
            "disagreements": [],
            "expectation_failures": [],
            "passed": True,
        }

    def test_gate_covers_exactly_10000_cases_and_is_hash_bound(self) -> None:
        reports = [self._report(index) for index in range(10)]
        gate = build_gate_report(reports)
        self.assertEqual("ailig.pure-fuzz-gate/0.1", gate["schema"])
        self.assertEqual(10, gate["shards"])
        self.assertEqual(10_000, gate["total_cases"])
        self.assertEqual(8_000, gate["valid_expected"])
        self.assertEqual(2_000, gate["overflow_expected"])
        self.assertEqual(10, len(gate["shard_evidence_sha256"]))
        unsigned = {key: value for key, value in gate.items() if key != "gate_sha256"}
        self.assertEqual(canonical_hash(unsigned), gate["gate_sha256"])
        self.assertEqual(gate, build_gate_report(copy.deepcopy(reports)))

    def test_failed_or_mismatched_shard_fails_closed(self) -> None:
        reports = [self._report(index) for index in range(10)]
        for mutate, message in (
            (lambda value: value[3].update(passed=False), "differential fuzz failed"),
            (lambda value: value[4].update(seed=123), "seed mismatch"),
            (lambda value: value[5]["disagreements"].append({"case": "x"}), "runtime disagreement"),
            (lambda value: value.pop(), "expected exactly 10 shard reports"),
        ):
            candidate = copy.deepcopy(reports)
            mutate(candidate)
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    build_gate_report(candidate)

    def test_load_reports_requires_complete_exact_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index in range(10):
                (root / f"shard-{index}.json").write_text(
                    json.dumps(self._report(index)), encoding="utf-8"
                )
            loaded = load_reports(root, 10)
            self.assertEqual([shard_seed(index) for index in range(10)], [item["seed"] for item in loaded])
            (root / "shard-10.json").write_text(json.dumps(self._report(0)), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unexpected shard reports"):
                load_reports(root, 10)

    def test_seed_schedule_is_stable_and_distinct(self) -> None:
        seeds = [shard_seed(index) for index in range(10)]
        self.assertEqual(DEFAULT_BASE_SEED, seeds[0])
        self.assertEqual(len(seeds), len(set(seeds)))
        self.assertEqual(0x10001, seeds[1] - seeds[0])


if __name__ == "__main__":
    unittest.main()
