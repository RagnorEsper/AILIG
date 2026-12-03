"""Seeded property fuzzing for AILIG pure integer execution."""

from __future__ import annotations

import argparse
import copy
import json
import random
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ailig.interpreter import ExecutionError, execute_module
from ailig.validator import ValidationError, load_json


ROOT = Path(__file__).resolve().parent
BASE = ROOT / "corpus" / "positive" / "pure_add.module.json"
RUST_MANIFEST = ROOT / "validator-rs" / "Cargo.toml"
RANGES = {"i32": (-(2**31), 2**31 - 1), "i64": (-(2**63), 2**63 - 1)}


@dataclass(frozen=True)
class FuzzCase:
    name: str
    expected_success: bool
    module: Any


def _configure(module: dict[str, Any], value_type: str, left: int, right: int, index: int) -> None:
    module["module"] = f"fuzz.integer_add_{index}"
    module["provenance"]["source"] = f"seeded-fuzz-{index}"
    for operation in module["operations"]:
        for port in operation["inputs"] + operation["outputs"]:
            if port["type"] in RANGES:
                port["type"] = value_type
    module["operations"][0]["outputs"][0]["value"] = left
    module["operations"][1]["outputs"][0]["value"] = right


def generate_fuzz_cases(seed: int = 0xA11CDB05, count: int = 1000) -> list[FuzzCase]:
    if count < 10:
        raise ValueError("count must be at least 10")
    rng = random.Random(seed)
    base = load_json(BASE)
    valid_count = count * 4 // 5
    cases: list[FuzzCase] = []
    for index in range(count):
        value_type = "i32" if index % 2 == 0 else "i64"
        minimum, maximum = RANGES[value_type]
        expected_success = index < valid_count
        if expected_success:
            left = rng.randint(minimum, maximum)
            right_min = max(minimum, minimum - left)
            right_max = min(maximum, maximum - left)
            right = rng.randint(right_min, right_max)
        else:
            delta = rng.randint(0, 100_000)
            extra = rng.randint(1, 100_000)
            if index % 4 < 2:
                left = maximum - delta
                right = delta + extra
                right = min(right, maximum)
                if left + right <= maximum:
                    right = delta + 1
            else:
                left = minimum + delta
                right = -(delta + extra)
                right = max(right, minimum)
                if left + right >= minimum:
                    right = -(delta + 1)
        module = copy.deepcopy(base)
        _configure(module, value_type, left, right, index)
        category = "valid" if expected_success else "overflow"
        cases.append(FuzzCase(f"{category}_{index:04d}.module.json", expected_success, module))
    return cases


def _python(cases: list[FuzzCase]) -> dict[str, dict[str, Any]]:
    results = {}
    for case in cases:
        try:
            result = execute_module(case.module).as_dict()
        except (ValidationError, ExecutionError) as error:
            results[case.name] = {"success": False, "error": str(error)}
        else:
            results[case.name] = {"success": True, "result": result}
    return results


def _rust(cases: list[FuzzCase], release: bool) -> dict[str, dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="ailig-fuzz-") as directory:
        root = Path(directory)
        for case in cases:
            (root / case.name).write_text(json.dumps(case.module, ensure_ascii=False), encoding="utf-8")
        command = ["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST)]
        if release:
            command.append("--release")
        command.extend(["--", "execute-batch", str(root)])
        completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
        return {record["file"]: record for record in map(json.loads, completed.stdout.splitlines())}


def run_fuzz(seed: int = 0xA11CDB05, count: int = 1000, release: bool = False) -> dict[str, Any]:
    cases = generate_fuzz_cases(seed, count)
    python = _python(cases)
    rust = _rust(cases, release)
    disagreements = []
    expectation_failures = []
    for case in cases:
        py = python[case.name]
        rs = rust[case.name]
        if py["success"] != rs["success"] or (py["success"] and py["result"] != rs["result"]):
            disagreements.append({"case": case.name, "python": py, "rust": rs})
        if py["success"] != case.expected_success or rs["success"] != case.expected_success:
            expectation_failures.append(
                {"case": case.name, "expected_success": case.expected_success, "python": py["success"], "rust": rs["success"]}
            )
    return {
        "schema": "ailig.pure-fuzz/0.1",
        "seed": seed,
        "cases": len(cases),
        "valid_expected": sum(case.expected_success for case in cases),
        "overflow_expected": sum(not case.expected_success for case in cases),
        "disagreements": disagreements,
        "expectation_failures": expectation_failures,
        "passed": not disagreements and not expectation_failures,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seeded differential fuzzing of AILIG pure integer addition")
    parser.add_argument("--seed", type=lambda value: int(value, 0), default=0xA11CDB05)
    parser.add_argument("--cases", type=int, default=1000)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_fuzz(args.seed, args.cases, args.release)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error), "passed": False}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
