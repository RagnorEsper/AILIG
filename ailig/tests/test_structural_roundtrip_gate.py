from __future__ import annotations

import unittest
from unittest.mock import patch

from ailig.structural_fuzz import generate_structural_cases
from ailig.structural_roundtrip_gate import (
    BASE_SEED,
    EXPECTED_TOTAL_VALID,
    EXPECTED_VALID_PER_SHARD,
    ROUNDTRIP_CASES_PER_SHARD,
    ROUNDTRIP_SHARDS,
    build_structural_roundtrip_gate,
)


class StructuralRoundTripGateTests(unittest.TestCase):
    def test_canonical_campaign_targets_exactly_10k_valid_round_trips(self) -> None:
        self.assertEqual(10, ROUNDTRIP_SHARDS)
        self.assertEqual(1250, ROUNDTRIP_CASES_PER_SHARD)
        self.assertEqual(1000, EXPECTED_VALID_PER_SHARD)
        self.assertEqual(10000, EXPECTED_TOTAL_VALID)

    def test_small_campaign_round_trips_all_valid_cases(self) -> None:
        gate = build_structural_roundtrip_gate(seeds=(BASE_SEED,), cases_per_shard=100)
        self.assertTrue(gate["passed"])
        self.assertEqual(80, gate["roundtrip_checked"])
        self.assertEqual([], gate["failures"])
        self.assertEqual(
            {"valid-ordered": 40, "valid-shuffled": 40},
            gate["categories"],
        )
        self.assertEqual(1, len(gate["evidence"]))
        self.assertEqual(80, gate["evidence"][0]["valid_cases"])
        self.assertEqual(64, len(gate["gate_sha256"]))

    def test_gate_fails_closed_when_a_shard_has_wrong_valid_count(self) -> None:
        original = generate_structural_cases(seed=BASE_SEED, count=100)
        reduced = [case for case in original if case.expected_success][:79]
        with patch(
            "ailig.structural_roundtrip_gate.generate_structural_cases",
            return_value=reduced,
        ):
            with self.assertRaisesRegex(ValueError, "expected 80 valid cases"):
                build_structural_roundtrip_gate(seeds=(BASE_SEED,), cases_per_shard=100)


if __name__ == "__main__":
    unittest.main()
