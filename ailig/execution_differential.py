"""Differential result testing for the Python and Rust pure AILIG interpreters."""

from __future__ import annotations

import argparse
import copy
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ailig.interpreter import ExecutionError, execute_module
from ailig.g_parser import compile_g
from ailig.validator import ValidationError, load_json


ROOT = Path(__file__).resolve().parent
POSITIVE = ROOT / "corpus" / "positive"
RUST_MANIFEST = ROOT / "validator-rs" / "Cargo.toml"


@dataclass(frozen=True)
class ExecutionCase:
    name: str
    expected_success: bool
    module: Any


def _set_integer_type(module: dict[str, Any], value_type: str) -> None:
    for operation in module["operations"]:
        for port in operation["inputs"] + operation["outputs"]:
            if port["type"] in {"i32", "i64"}:
                port["type"] = value_type


def _cyclic_module(index: int) -> dict[str, Any]:
    module = load_json(POSITIVE / "pure_add.module.json")
    module["module"] = f"generated.execution_cycle_{index}"
    module["operations"] = [
        {
            "id": "a",
            "op": "arith.add",
            "inputs": [
                {"name": "x", "type": "i64", "from": "b"},
                {"name": "seed", "type": "i64", "value": 1},
            ],
            "outputs": [{"name": "x", "type": "i64"}],
            "effects": [],
            "contracts": [],
        },
        {
            "id": "b",
            "op": "arith.add",
            "inputs": [
                {"name": "x", "type": "i64", "from": "a"},
                {"name": "seed", "type": "i64", "value": 1},
            ],
            "outputs": [{"name": "x", "type": "i64"}],
            "effects": [],
            "contracts": [],
        },
        {
            "id": "return",
            "op": "result.return",
            "inputs": [{"name": "x", "type": "i64", "from": "a"}],
            "outputs": [],
            "effects": [],
            "contracts": [],
        },
    ]
    return module


def generate_execution_cases() -> list[ExecutionCase]:
    base = load_json(POSITIVE / "pure_add.module.json")
    cases: list[ExecutionCase] = []
    pairs = [
        (0, 0), (1, 2), (-1, 1), (-7, -9), (100, -30), (2**15, 2**15),
        (2**30, -(2**29)), (2**20, 3),
    ]
    for index in range(32):
        module = copy.deepcopy(base)
        value_type = "i32" if index % 2 == 0 else "i64"
        left, right = pairs[index % len(pairs)]
        module["module"] = f"generated.execution_valid_{index}"
        module["provenance"]["source"] = f"execution-differential-{index}"
        _set_integer_type(module, value_type)
        module["operations"][0]["outputs"][0]["value"] = left
        module["operations"][1]["outputs"][0]["value"] = right
        cases.append(ExecutionCase(f"valid_{index:03d}.module.json", True, module))

    extended = [
        ("arith.sub", "i32", 7, 9),
        ("arith.sub", "i64", -(2**40), 17),
        ("arith.sub", "i32", -(2**31), 0),
        ("arith.sub", "i64", 2**62, -(2**61)),
        ("arith.mul", "i32", 7, -9),
        ("arith.mul", "i64", 2**30, 2**30),
        ("arith.mul", "i32", -(2**15), 2**15),
        ("arith.mul", "i64", 0, -(2**63)),
    ]
    for index, (op, value_type, left, right) in enumerate(extended):
        module = copy.deepcopy(base)
        module["module"] = f"generated.execution_{op.replace('.', '_')}_{index}"
        _set_integer_type(module, value_type)
        module["operations"][0]["outputs"][0]["value"] = left
        module["operations"][1]["outputs"][0]["value"] = right
        module["operations"][2]["op"] = op
        cases.append(ExecutionCase(f"extended_{index:03d}.module.json", True, module))

    comparisons = [
        ("cmp.eq", "i32", 0, 0),
        ("cmp.eq", "i64", -7, 7),
        ("cmp.eq", "i32", -(2**31), -(2**31)),
        ("cmp.eq", "i64", 2**63 - 1, 2**63 - 1),
        ("cmp.lt", "i32", -1, 0),
        ("cmp.lt", "i64", 9, 3),
        ("cmp.lt", "i32", -(2**31), 2**31 - 1),
        ("cmp.lt", "i64", 2**63 - 1, -(2**63)),
    ]
    for index, (op, value_type, left, right) in enumerate(comparisons):
        module = copy.deepcopy(base)
        module["module"] = f"generated.execution_{op.replace('.', '_')}_{index}"
        _set_integer_type(module, value_type)
        module["operations"][0]["outputs"][0]["value"] = left
        module["operations"][1]["outputs"][0]["value"] = right
        module["operations"][2]["op"] = op
        module["operations"][2]["outputs"][0]["type"] = "bool"
        module["operations"][3]["inputs"][0]["type"] = "bool"
        cases.append(ExecutionCase(f"comparison_{index:03d}.module.json", True, module))

    for index in range(8):
        module = copy.deepcopy(base)
        value_type = "i32" if index % 2 == 0 else "i64"
        condition = index % 4 < 2
        _set_integer_type(module, value_type)
        module["module"] = f"generated.execution_select_{index}"
        module["operations"][0]["outputs"][0]["value"] = -17
        module["operations"][1]["outputs"][0]["value"] = 29
        module["operations"].insert(0, {
            "id": "condition", "op": "const.bool", "inputs": [],
            "outputs": [{"name": "condition", "type": "bool", "value": condition}],
            "effects": [], "contracts": [],
        })
        selector = module["operations"][3]
        selector["id"] = "selected"
        selector["op"] = "value.select"
        selector["inputs"] = [
            {"name": "condition", "type": "bool", "from": "condition"},
            {"name": "left", "type": value_type, "from": "left"},
            {"name": "right", "type": value_type, "from": "right"},
        ]
        selector["outputs"] = [{"name": "selected", "type": value_type}]
        module["operations"][4]["inputs"] = [{"name": "selected", "type": value_type, "from": "selected"}]
        cases.append(ExecutionCase(f"select_{index:03d}.module.json", True, module))

    overflow_specs = [
        ("i32", 2**31 - 1, 1),
        ("i32", -(2**31), -1),
        ("i64", 2**63 - 1, 1),
        ("i64", -(2**63), -1),
    ]
    for index, (value_type, left, right) in enumerate(overflow_specs):
        module = copy.deepcopy(base)
        module["module"] = f"generated.execution_overflow_{index}"
        _set_integer_type(module, value_type)
        module["operations"][0]["outputs"][0]["value"] = left
        module["operations"][1]["outputs"][0]["value"] = right
        cases.append(ExecutionCase(f"overflow_{index:03d}.module.json", False, module))

    extended_overflow = [
        ("arith.sub", "i32", -(2**31), 1),
        ("arith.sub", "i64", 2**63 - 1, -1),
        ("arith.mul", "i32", 2**30, 4),
        ("arith.mul", "i64", 2**62, 4),
    ]
    for index, (op, value_type, left, right) in enumerate(extended_overflow):
        module = copy.deepcopy(base)
        module["module"] = f"generated.execution_{op.replace('.', '_')}_overflow_{index}"
        _set_integer_type(module, value_type)
        module["operations"][0]["outputs"][0]["value"] = left
        module["operations"][1]["outputs"][0]["value"] = right
        module["operations"][2]["op"] = op
        cases.append(ExecutionCase(f"extended_overflow_{index:03d}.module.json", False, module))

    cases.append(ExecutionCase("cycle_000.module.json", False, _cyclic_module(0)))
    cases.append(ExecutionCase("cycle_001.module.json", False, _cyclic_module(1)))
    writer = load_json(POSITIVE / "file_writer.module.json")
    cases.append(ExecutionCase("effect_000.module.json", False, writer))
    writer_variant = copy.deepcopy(writer)
    writer_variant["module"] = "generated.execution_effect_1"
    cases.append(ExecutionCase("effect_001.module.json", False, writer_variant))
    g_path = ROOT / "examples" / "pure_choice.ailig"
    cases.append(
        ExecutionCase(
            "g_compiled_000.module.json",
            True,
            compile_g(g_path.read_text(encoding="utf-8"), source_name=g_path.as_posix()),
        )
    )
    assert len(cases) == 69
    return cases


def _python_results(cases: list[ExecutionCase]) -> dict[str, dict[str, Any]]:
    results = {}
    for case in cases:
        try:
            result = execute_module(case.module).as_dict()
        except (ValidationError, ExecutionError) as error:
            results[case.name] = {"success": False, "error": str(error)}
        else:
            results[case.name] = {"success": True, "result": result}
    return results


def _rust_results(cases: list[ExecutionCase]) -> dict[str, dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="ailig-execution-") as directory:
        root = Path(directory)
        for case in cases:
            (root / case.name).write_text(json.dumps(case.module, ensure_ascii=False, indent=2), encoding="utf-8")
        completed = subprocess.run(
            ["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST), "--", "execute-batch", str(root)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
        return {record["file"]: record for record in map(json.loads, completed.stdout.splitlines())}


def run_execution_campaign() -> dict[str, Any]:
    cases = generate_execution_cases()
    python = _python_results(cases)
    rust = _rust_results(cases)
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
        "schema": "ailig.execution-differential/0.1",
        "cases": len(cases),
        "successful_expected": sum(case.expected_success for case in cases),
        "failures_expected": sum(not case.expected_success for case in cases),
        "disagreements": disagreements,
        "expectation_failures": expectation_failures,
        "passed": not disagreements and not expectation_failures,
    }


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description="Compare Python and Rust AILIG pure execution").parse_args(argv)
    try:
        report = run_execution_campaign()
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error), "passed": False}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
