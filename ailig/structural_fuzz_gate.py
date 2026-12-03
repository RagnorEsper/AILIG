"""Fail-closed aggregation for the structural differential fuzz campaign."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from ailig.validator import canonical_hash


SHARDS = 5
CASES_PER_SHARD = 1000
BASE_SEED = 0xA11C5A00
SEED_STRIDE = 0x10001
EXPECTED_SEEDS = tuple(BASE_SEED + shard * SEED_STRIDE for shard in range(SHARDS))


def _fail(message: str) -> None:
    raise ValueError(message)


def build_structural_fuzz_gate(directory: Path) -> dict[str, Any]:
    paths = sorted(directory.glob("*.json"))
    if len(paths) != SHARDS:
        _fail(f"expected exactly {SHARDS} structural fuzz reports, found {len(paths)}")

    reports = []
    seen_seeds = set()
    categories: Counter[str] = Counter()
    operations: Counter[str] = Counter()
    evidence = []
    for path in paths:
        report = json.loads(path.read_text(encoding="utf-8"))
        if report.get("schema") != "ailig.structural-fuzz/0.1":
            _fail(f"{path.name}: unexpected schema")
        seed = report.get("seed")
        if seed not in EXPECTED_SEEDS:
            _fail(f"{path.name}: unexpected seed {seed}")
        if seed in seen_seeds:
            _fail(f"{path.name}: duplicate seed {seed}")
        seen_seeds.add(seed)
        if report.get("cases") != CASES_PER_SHARD:
            _fail(f"{path.name}: expected {CASES_PER_SHARD} cases")
        if report.get("valid_expected") != 800 or report.get("invalid_expected") != 200:
            _fail(f"{path.name}: unexpected valid/invalid split")
        if report.get("passed") is not True:
            _fail(f"{path.name}: structural fuzz report did not pass")
        if report.get("disagreements") != [] or report.get("expectation_failures") != []:
            _fail(f"{path.name}: report contains failures")
        shard_categories = report.get("categories")
        shard_operations = report.get("operations")
        if not isinstance(shard_categories, dict) or not isinstance(shard_operations, dict):
            _fail(f"{path.name}: coverage summaries are missing")
        categories.update(shard_categories)
        operations.update(shard_operations)
        evidence.append({"seed": seed, "report_sha256": canonical_hash(report)})
        reports.append(report)

    if seen_seeds != set(EXPECTED_SEEDS):
        _fail("structural fuzz campaign is missing one or more canonical seeds")
    required_categories = {
        "valid-ordered",
        "valid-shuffled",
        "overflow",
        "cycle",
        "missing-source",
        "type-mismatch",
        "invalid-bool",
    }
    if not required_categories.issubset(categories):
        _fail("structural fuzz campaign is missing required categories")
    required_operations = {
        "const.int",
        "const.bool",
        "arith.add",
        "arith.sub",
        "arith.mul",
        "cmp.eq",
        "cmp.lt",
        "value.select",
        "result.return",
    }
    if not required_operations.issubset(operations):
        _fail("structural fuzz campaign is missing required operations")

    unsigned = {
        "schema": "ailig.structural-fuzz-gate/0.1",
        "shards": SHARDS,
        "cases": SHARDS * CASES_PER_SHARD,
        "valid_expected": sum(report["valid_expected"] for report in reports),
        "invalid_expected": sum(report["invalid_expected"] for report in reports),
        "categories": dict(sorted(categories.items())),
        "operations": dict(sorted(operations.items())),
        "max_operations": max(report["max_operations"] for report in reports),
        "evidence": sorted(evidence, key=lambda item: item["seed"]),
        "passed": True,
    }
    return {**unsigned, "gate_sha256": canonical_hash(unsigned)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aggregate the canonical structural fuzz campaign")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    try:
        gate = build_structural_fuzz_gate(args.directory)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error), "passed": False}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(gate, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
