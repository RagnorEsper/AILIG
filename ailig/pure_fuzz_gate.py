"""Aggregate the Stage 1 10k pure differential fuzz campaign fail-closed."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Iterable

from ailig.validator import canonical_hash

SCHEMA = "ailig.pure-fuzz-gate/0.1"
SHARD_SCHEMA = "ailig.pure-fuzz/0.1"
DEFAULT_SHARDS = 10
DEFAULT_CASES_PER_SHARD = 1000
DEFAULT_BASE_SEED = 0xA11CDB05
SEED_STRIDE = 0x10001


def shard_seed(index: int, base_seed: int = DEFAULT_BASE_SEED) -> int:
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        raise ValueError("shard index must be a non-negative integer")
    return base_seed + index * SEED_STRIDE


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_shard(report: Any, *, index: int, cases_per_shard: int, base_seed: int) -> dict[str, Any]:
    _require(isinstance(report, dict), f"shard {index}: report must be an object")
    expected_members = {
        "schema",
        "seed",
        "cases",
        "valid_expected",
        "overflow_expected",
        "disagreements",
        "expectation_failures",
        "passed",
    }
    _require(set(report) == expected_members, f"shard {index}: report members differ")
    _require(report["schema"] == SHARD_SCHEMA, f"shard {index}: unsupported schema")
    _require(report["seed"] == shard_seed(index, base_seed), f"shard {index}: seed mismatch")
    _require(report["cases"] == cases_per_shard, f"shard {index}: case count mismatch")
    _require(
        report["valid_expected"] + report["overflow_expected"] == cases_per_shard,
        f"shard {index}: expectation counts mismatch",
    )
    _require(report["valid_expected"] == cases_per_shard * 4 // 5, f"shard {index}: valid count mismatch")
    _require(
        report["overflow_expected"] == cases_per_shard - cases_per_shard * 4 // 5,
        f"shard {index}: overflow count mismatch",
    )
    _require(report["passed"] is True, f"shard {index}: differential fuzz failed")
    _require(report["disagreements"] == [], f"shard {index}: runtime disagreement")
    _require(report["expectation_failures"] == [], f"shard {index}: expectation failure")
    return report


def build_gate_report(
    reports: Iterable[dict[str, Any]],
    *,
    shards: int = DEFAULT_SHARDS,
    cases_per_shard: int = DEFAULT_CASES_PER_SHARD,
    base_seed: int = DEFAULT_BASE_SEED,
) -> dict[str, Any]:
    _require(shards > 0, "shards must be positive")
    _require(cases_per_shard >= 10, "cases per shard must be at least 10")
    materialized = list(reports)
    _require(len(materialized) == shards, f"expected exactly {shards} shard reports")

    validated = [
        validate_shard(report, index=index, cases_per_shard=cases_per_shard, base_seed=base_seed)
        for index, report in enumerate(materialized)
    ]
    seeds = [report["seed"] for report in validated]
    _require(len(seeds) == len(set(seeds)), "shard seeds must be unique")

    unsigned = {
        "schema": SCHEMA,
        "shards": shards,
        "cases_per_shard": cases_per_shard,
        "total_cases": shards * cases_per_shard,
        "base_seed": base_seed,
        "seed_stride": SEED_STRIDE,
        "valid_expected": sum(report["valid_expected"] for report in validated),
        "overflow_expected": sum(report["overflow_expected"] for report in validated),
        "shard_evidence_sha256": [canonical_hash(report) for report in validated],
        "passed": True,
    }
    return {**unsigned, "gate_sha256": canonical_hash(unsigned)}


def load_reports(directory: Path, shards: int) -> list[dict[str, Any]]:
    reports = []
    for index in range(shards):
        path = directory / f"shard-{index}.json"
        if not path.is_file():
            raise ValueError(f"missing shard report: {path.name}")
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError(f"invalid shard report {path.name}: {error}") from error
        reports.append(value)
    extras = sorted(path.name for path in directory.glob("shard-*.json") if path.name not in {f"shard-{i}.json" for i in range(shards)})
    if extras:
        raise ValueError(f"unexpected shard reports: {', '.join(extras)}")
    return reports


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aggregate the AILIG Stage 1 10k differential fuzz gate")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--shards", type=int, default=DEFAULT_SHARDS)
    parser.add_argument("--cases-per-shard", type=int, default=DEFAULT_CASES_PER_SHARD)
    parser.add_argument("--base-seed", type=lambda value: int(value, 0), default=DEFAULT_BASE_SEED)
    args = parser.parse_args(argv)
    try:
        report = build_gate_report(
            load_reports(args.directory, args.shards),
            shards=args.shards,
            cases_per_shard=args.cases_per_shard,
            base_seed=args.base_seed,
        )
    except ValueError as error:
        print(json.dumps({"passed": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
