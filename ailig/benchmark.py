"""Reproducible bootstrap benchmark for AILIG validators.

The benchmark is deliberately dependency-free. It is not a competitive performance
claim; it records a repeatable baseline for detecting large regressions while the
formats and validators evolve.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from ailig.validator import VALIDATORS, canonical_hash, load_json


def _artifacts(corpus: Path) -> list[tuple[bool, str, Path]]:
    result: list[tuple[bool, str, Path]] = []
    for expected, directory in ((True, corpus / "positive"), (False, corpus / "negative")):
        for path in sorted(directory.glob("*.json")):
            kind = path.name.split(".")[-2]
            if kind not in VALIDATORS:
                raise ValueError(f"unknown corpus kind in {path}")
            result.append((expected, kind, path))
    if not result:
        raise ValueError(f"empty corpus: {corpus}")
    return result


def _percentile(samples: list[int], percentile: float) -> int:
    ordered = sorted(samples)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * percentile)))
    return ordered[index]


def run_benchmark(corpus: str | Path, iterations: int = 100, warmup: int = 10) -> dict[str, Any]:
    if iterations < 1 or warmup < 0:
        raise ValueError("iterations must be positive and warmup cannot be negative")
    corpus_path = Path(corpus)
    artifacts = _artifacts(corpus_path)

    def cycle() -> tuple[int, int]:
        accepted = rejected = 0
        for expected, kind, path in artifacts:
            value = load_json(path)
            try:
                VALIDATORS[kind](value)
            except ValueError:
                if expected:
                    raise
                rejected += 1
            else:
                if not expected:
                    raise AssertionError(f"negative artifact accepted: {path}")
                canonical_hash(value)
                accepted += 1
        return accepted, rejected

    for _ in range(warmup):
        cycle()
    samples: list[int] = []
    accepted = rejected = 0
    for _ in range(iterations):
        started = time.perf_counter_ns()
        accepted, rejected = cycle()
        samples.append(time.perf_counter_ns() - started)

    total_artifacts = len(artifacts) * iterations
    total_ns = sum(samples)
    return {
        "schema": "ailig.benchmark/0.1",
        "validator": "python-reference/0.1",
        "environment": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
        },
        "corpus": {
            "artifacts": len(artifacts),
            "positive": accepted,
            "negative": rejected,
        },
        "run": {
            "iterations": iterations,
            "warmup": warmup,
            "total_validations": total_artifacts,
            "total_ns": total_ns,
            "artifacts_per_second": round(total_artifacts / (total_ns / 1_000_000_000), 2),
            "cycle_ns_min": min(samples),
            "cycle_ns_median": int(statistics.median(samples)),
            "cycle_ns_p95": _percentile(samples, 0.95),
            "cycle_ns_max": max(samples),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark the AILIG reference validator")
    parser.add_argument("--corpus", type=Path, default=Path(__file__).parent / "corpus")
    parser.add_argument("--iterations", type=int, default=100)
    parser.add_argument("--warmup", type=int, default=10)
    args = parser.parse_args(argv)
    try:
        result = run_benchmark(args.corpus, args.iterations, args.warmup)
    except (OSError, ValueError, AssertionError) as error:
        print(json.dumps({"error": str(error)}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
