"""Seeded structural differential fuzzing for the pure AILIG CIR subset."""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ailig.interpreter import ExecutionError, execute_module
from ailig.validator import ValidationError


ROOT = Path(__file__).resolve().parent
RUST_MANIFEST = ROOT / "validator-rs" / "Cargo.toml"
RANGES = {"i32": (-(2**31), 2**31 - 1), "i64": (-(2**63), 2**63 - 1)}
ARITHMETIC = ("arith.add", "arith.sub", "arith.mul")
COMPARISONS = ("cmp.eq", "cmp.lt")


@dataclass(frozen=True)
class StructuralCase:
    name: str
    expected_success: bool
    category: str
    module: dict[str, Any]


def _module(name: str, operations: list[dict[str, Any]], entrypoint: str) -> dict[str, Any]:
    return {
        "schema": "ailig.module/0.1",
        "module": name,
        "profile": "pure",
        "capabilities": [],
        "operations": operations,
        "entrypoints": [entrypoint],
        "provenance": {
            "author": "CDBOS",
            "license": "Apache-2.0",
            "source": "seeded-structural-fuzz",
        },
    }


def _const(operation_id: str, output: str, value_type: str, value: int) -> dict[str, Any]:
    return {
        "id": operation_id,
        "op": "const.int",
        "inputs": [],
        "outputs": [{"name": output, "type": value_type, "value": value}],
        "effects": [],
        "contracts": [],
    }


def _bool(operation_id: str, output: str, value: bool) -> dict[str, Any]:
    return {
        "id": operation_id,
        "op": "const.bool",
        "inputs": [],
        "outputs": [{"name": output, "type": "bool", "value": value}],
        "effects": [],
        "contracts": [],
    }


def _source(name: str, value_type: str, operation_id: str) -> dict[str, Any]:
    return {"name": name, "type": value_type, "from": operation_id}


def _arith(operation_id: str, output: str, value_type: str, op: str, left, right) -> dict[str, Any]:
    return {
        "id": operation_id,
        "op": op,
        "inputs": [_source(left[1], value_type, left[0]), _source(right[1], value_type, right[0])],
        "outputs": [{"name": output, "type": value_type}],
        "effects": [],
        "contracts": [],
    }


def _cmp(operation_id: str, output: str, value_type: str, op: str, left, right) -> dict[str, Any]:
    return {
        "id": operation_id,
        "op": op,
        "inputs": [_source(left[1], value_type, left[0]), _source(right[1], value_type, right[0])],
        "outputs": [{"name": output, "type": "bool"}],
        "effects": [],
        "contracts": [],
    }


def _select(operation_id: str, output: str, value_type: str, condition, when_true, when_false) -> dict[str, Any]:
    return {
        "id": operation_id,
        "op": "value.select",
        "inputs": [
            _source(condition[1], "bool", condition[0]),
            _source(when_true[1], value_type, when_true[0]),
            _source(when_false[1], value_type, when_false[0]),
        ],
        "outputs": [{"name": output, "type": value_type}],
        "effects": [],
        "contracts": [],
    }


def _return(operation_id: str, source, value_type: str) -> dict[str, Any]:
    return {
        "id": operation_id,
        "op": "result.return",
        "inputs": [_source(source[1], value_type, source[0])],
        "outputs": [],
        "effects": [],
        "contracts": [],
    }


def _apply(op: str, left: int, right: int) -> int:
    if op == "arith.add":
        return left + right
    if op == "arith.sub":
        return left - right
    return left * right


def _pick_two(rng: random.Random, values: list[tuple[str, str, int]]) -> tuple[tuple[str, str, int], tuple[str, str, int]]:
    left_index, right_index = rng.sample(range(len(values)), 2)
    return values[left_index], values[right_index]


def _valid_case(rng: random.Random, index: int) -> StructuralCase:
    value_type = "i32" if index % 2 == 0 else "i64"
    minimum, maximum = RANGES[value_type]
    operations: list[dict[str, Any]] = []
    values: list[tuple[str, str, int]] = []
    for seed_index in range(3):
        value = rng.randint(-20, 20)
        operation_id = f"seed{seed_index}"
        output = f"v{seed_index}"
        operations.append(_const(operation_id, output, value_type, value))
        values.append((operation_id, output, value))

    next_id = 3
    steps = rng.randint(3, 9)
    for _ in range(steps):
        mode = rng.randrange(3)
        if mode == 0:
            left, right = _pick_two(rng, values)
            choices = list(ARITHMETIC)
            rng.shuffle(choices)
            selected = None
            for op in choices:
                result = _apply(op, left[2], right[2])
                if minimum <= result <= maximum:
                    selected = (op, result)
                    break
            if selected is None:
                left, right = values[0], values[1]
                selected = ("arith.add", left[2] + right[2])
            operation_id = f"arith{next_id}"
            output = f"v{next_id}"
            operations.append(_arith(operation_id, output, value_type, selected[0], left, right))
            values.append((operation_id, output, selected[1]))
            next_id += 1
        elif mode == 1:
            left, right = _pick_two(rng, values)
            cmp_id = f"cmp{next_id}"
            cmp_output = f"b{next_id}"
            cmp_op = rng.choice(COMPARISONS)
            operations.append(_cmp(cmp_id, cmp_output, value_type, cmp_op, left, right))
            condition_value = left[2] == right[2] if cmp_op == "cmp.eq" else left[2] < right[2]
            next_id += 1
            when_true, when_false = _pick_two(rng, values)
            select_id = f"select{next_id}"
            select_output = f"v{next_id}"
            operations.append(
                _select(select_id, select_output, value_type, (cmp_id, cmp_output, condition_value), when_true, when_false)
            )
            selected_value = when_true[2] if condition_value else when_false[2]
            values.append((select_id, select_output, selected_value))
            next_id += 1
        else:
            bool_id = f"bool{next_id}"
            bool_output = f"b{next_id}"
            condition_value = bool(rng.getrandbits(1))
            operations.append(_bool(bool_id, bool_output, condition_value))
            next_id += 1
            when_true, when_false = _pick_two(rng, values)
            select_id = f"select{next_id}"
            select_output = f"v{next_id}"
            operations.append(
                _select(select_id, select_output, value_type, (bool_id, bool_output, condition_value), when_true, when_false)
            )
            selected_value = when_true[2] if condition_value else when_false[2]
            values.append((select_id, select_output, selected_value))
            next_id += 1

    return_id = "return"
    operations.append(_return(return_id, values[-1], value_type))
    shuffled = index % 2 == 1
    if shuffled:
        rng.shuffle(operations)
    module = _module(f"fuzz.structural.valid_{index}", operations, return_id)
    category = "valid-shuffled" if shuffled else "valid-ordered"
    return StructuralCase(f"valid_{index:04d}.module.json", True, category, module)


def _invalid_case(index: int) -> StructuralCase:
    value_type = "i32" if index % 2 == 0 else "i64"
    minimum, maximum = RANGES[value_type]
    category_index = (index // 5) % 5
    if category_index == 0:
        operations = [
            _const("left", "left", value_type, maximum),
            _const("right", "right", value_type, 1),
            _arith("overflow", "overflow", value_type, "arith.add", ("left", "left", maximum), ("right", "right", 1)),
            _return("return", ("overflow", "overflow", 0), value_type),
        ]
        category = "overflow"
    elif category_index == 1:
        operations = [
            {
                "id": "a", "op": "arith.add",
                "inputs": [_source("b", value_type, "b"), {"name": "seed_a", "type": value_type, "value": 1}],
                "outputs": [{"name": "a", "type": value_type}], "effects": [], "contracts": [],
            },
            {
                "id": "b", "op": "arith.add",
                "inputs": [_source("a", value_type, "a"), {"name": "seed_b", "type": value_type, "value": 1}],
                "outputs": [{"name": "b", "type": value_type}], "effects": [], "contracts": [],
            },
            _return("return", ("a", "a", 0), value_type),
        ]
        category = "cycle"
    elif category_index == 2:
        operations = [
            _const("known", "known", value_type, 1),
            {
                "id": "broken", "op": "arith.add",
                "inputs": [_source("known", value_type, "known"), _source("ghost", value_type, "missing")],
                "outputs": [{"name": "broken", "type": value_type}], "effects": [], "contracts": [],
            },
            _return("return", ("broken", "broken", 0), value_type),
        ]
        category = "missing-source"
    elif category_index == 3:
        other_type = "i64" if value_type == "i32" else "i32"
        operations = [
            _const("left", "left", value_type, 1),
            _const("right", "right", other_type, 2),
            {
                "id": "mixed", "op": "arith.add",
                "inputs": [_source("left", value_type, "left"), _source("right", other_type, "right")],
                "outputs": [{"name": "mixed", "type": value_type}], "effects": [], "contracts": [],
            },
            _return("return", ("mixed", "mixed", 0), value_type),
        ]
        category = "type-mismatch"
    else:
        operations = [
            {
                "id": "flag", "op": "const.bool", "inputs": [],
                "outputs": [{"name": "flag", "type": "bool", "value": 1}],
                "effects": [], "contracts": [],
            },
            {
                "id": "return", "op": "result.return",
                "inputs": [_source("flag", "bool", "flag")],
                "outputs": [], "effects": [], "contracts": [],
            },
        ]
        category = "invalid-bool"
    module = _module(f"fuzz.structural.{category}_{index}", operations, "return")
    return StructuralCase(f"invalid_{index:04d}.module.json", False, category, module)


def generate_structural_cases(seed: int = 0xA11C5A00, count: int = 1000) -> list[StructuralCase]:
    if count < 25:
        raise ValueError("count must be at least 25")
    rng = random.Random(seed)
    cases = []
    for index in range(count):
        cases.append(_invalid_case(index) if index % 5 == 4 else _valid_case(rng, index))
    return cases


def _python(cases: list[StructuralCase]) -> dict[str, dict[str, Any]]:
    results = {}
    for case in cases:
        try:
            result = execute_module(case.module).as_dict()
        except (ValidationError, ExecutionError) as error:
            results[case.name] = {"success": False, "error": str(error)}
        else:
            results[case.name] = {"success": True, "result": result}
    return results


def _rust(cases: list[StructuralCase], release: bool) -> dict[str, dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="ailig-structural-fuzz-") as directory:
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


def run_structural_fuzz(seed: int = 0xA11C5A00, count: int = 1000, release: bool = False) -> dict[str, Any]:
    cases = generate_structural_cases(seed, count)
    python = _python(cases)
    rust = _rust(cases, release)
    disagreements = []
    expectation_failures = []
    categories = Counter(case.category for case in cases)
    operations = Counter(operation["op"] for case in cases for operation in case.module["operations"])
    for case in cases:
        py = python[case.name]
        rs = rust[case.name]
        if py["success"] != rs["success"] or (py["success"] and py["result"] != rs["result"]):
            disagreements.append({"case": case.name, "category": case.category, "python": py, "rust": rs})
        if py["success"] != case.expected_success or rs["success"] != case.expected_success:
            expectation_failures.append(
                {
                    "case": case.name,
                    "category": case.category,
                    "expected_success": case.expected_success,
                    "python": py["success"],
                    "rust": rs["success"],
                }
            )
    return {
        "schema": "ailig.structural-fuzz/0.1",
        "seed": seed,
        "cases": len(cases),
        "valid_expected": sum(case.expected_success for case in cases),
        "invalid_expected": sum(not case.expected_success for case in cases),
        "categories": dict(sorted(categories.items())),
        "operations": dict(sorted(operations.items())),
        "max_operations": max(len(case.module["operations"]) for case in cases),
        "disagreements": disagreements,
        "expectation_failures": expectation_failures,
        "passed": not disagreements and not expectation_failures,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seeded structural Python/Rust differential fuzzing")
    parser.add_argument("--seed", type=lambda value: int(value, 0), default=0xA11C5A00)
    parser.add_argument("--cases", type=int, default=1000)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = run_structural_fuzz(args.seed, args.cases, args.release)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error), "passed": False}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
