"""Canonical CIR 0.1 round-trip gate over the structural fuzz corpus."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from typing import Any

from ailig.cir_0_1 import decode_0_1, encode_0_1
from ailig.structural_fuzz import generate_structural_cases
from ailig.structural_fuzz_gate import BASE_SEED, SEED_STRIDE
from ailig.validator import ValidationError, canonical_bytes, canonical_hash


ROUNDTRIP_SHARDS = 10
ROUNDTRIP_CASES_PER_SHARD = 1250
EXPECTED_SEEDS = tuple(
    BASE_SEED + shard * SEED_STRIDE for shard in range(ROUNDTRIP_SHARDS)
)
EXPECTED_VALID_PER_SHARD = ROUNDTRIP_CASES_PER_SHARD * 4 // 5
EXPECTED_TOTAL_VALID = ROUNDTRIP_SHARDS * EXPECTED_VALID_PER_SHARD


def build_structural_roundtrip_gate(
    *,
    seeds: tuple[int, ...] = EXPECTED_SEEDS,
    cases_per_shard: int = ROUNDTRIP_CASES_PER_SHARD,
) -> dict[str, Any]:
    if not seeds:
        raise ValueError("round-trip campaign requires at least one seed")
    if cases_per_shard < 25 or cases_per_shard % 5 != 0:
        raise ValueError("cases_per_shard must be a multiple of 5 and at least 25")

    expected_valid_per_shard = cases_per_shard * 4 // 5
    expected_total_valid = len(seeds) * expected_valid_per_shard
    failures: list[dict[str, Any]] = []
    categories: Counter[str] = Counter()
    evidence: list[dict[str, Any]] = []
    checked = 0

    for seed in seeds:
        cases = generate_structural_cases(seed=seed, count=cases_per_shard)
        valid_cases = [case for case in cases if case.expected_success]
        if len(valid_cases) != expected_valid_per_shard:
            raise ValueError(
                f"seed {seed}: expected {expected_valid_per_shard} valid cases, "
                f"found {len(valid_cases)}"
            )

        shard_hashes: list[str] = []
        for case in valid_cases:
            categories[case.category] += 1
            checked += 1
            try:
                semantic = decode_0_1(case.module)
                source_name = case.module["provenance"]["source"]
                canonical = encode_0_1(semantic, source_name=source_name)
                decoded_again = decode_0_1(canonical)
                canonical_again = encode_0_1(decoded_again, source_name=source_name)
            except (KeyError, TypeError, ValueError, ValidationError) as error:
                failures.append(
                    {"case": case.name, "category": case.category, "error": str(error)}
                )
                continue

            first_bytes = canonical_bytes(canonical)
            second_bytes = canonical_bytes(canonical_again)
            first_hash = canonical_hash(canonical)
            second_hash = canonical_hash(canonical_again)
            if semantic != decoded_again or first_bytes != second_bytes or first_hash != second_hash:
                failures.append(
                    {
                        "case": case.name,
                        "category": case.category,
                        "first_sha256": first_hash,
                        "second_sha256": second_hash,
                    }
                )
                continue
            shard_hashes.append(first_hash)

        evidence.append(
            {
                "seed": seed,
                "valid_cases": len(valid_cases),
                "case_hashes_sha256": canonical_hash(shard_hashes),
            }
        )

    if checked != expected_total_valid:
        raise ValueError(
            f"expected exactly {expected_total_valid} valid round trips, checked {checked}"
        )
    required_categories = {"valid-ordered", "valid-shuffled"}
    if set(categories) != required_categories:
        raise ValueError("round-trip campaign is missing ordered or shuffled valid cases")

    unsigned = {
        "schema": "ailig.structural-roundtrip-gate/0.1",
        "shards": len(seeds),
        "cases_per_shard": cases_per_shard,
        "roundtrip_checked": checked,
        "categories": dict(sorted(categories.items())),
        "failures": failures,
        "evidence": evidence,
        "passed": not failures,
    }
    return {**unsigned, "gate_sha256": canonical_hash(unsigned)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate canonical CIR 0.1 round trips over the structural corpus"
    )
    parser.parse_args(argv)
    try:
        gate = build_structural_roundtrip_gate()
    except (ValueError, ValidationError) as error:
        print(json.dumps({"error": str(error), "passed": False}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(gate, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if gate["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
