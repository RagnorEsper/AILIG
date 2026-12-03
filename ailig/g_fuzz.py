"""Seeded property campaign for textual AILIG-G programs and both interpreters."""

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

from ailig.g_formatter import format_g
from ailig.g_parser import compile_g, compile_g_with_source_map
from ailig.interpreter import execute_module


ROOT = Path(__file__).resolve().parent
RUST_MANIFEST = ROOT / "validator-rs" / "Cargo.toml"
RANGES = {"i32": (-(2**31), 2**31 - 1), "i64": (-(2**63), 2**63 - 1)}


@dataclass(frozen=True)
class GeneratedProgram:
    name: str
    source: str
    module: dict[str, Any]


def generate_programs(seed: int = 0xA11CDB05, count: int = 200) -> list[GeneratedProgram]:
    if count < 1:
        raise ValueError("count must be positive")
    rng = random.Random(seed)
    programs = []
    for index in range(count):
        value_type = "i32" if index % 2 == 0 else "i64"
        values: list[tuple[str, str, int | bool]] = []
        lines = ["ailig 0.1", f"module generated.g_{index}", "profile pure", ""]
        for name, literal in (("a", rng.randint(-1000, 1000)), ("b", rng.randint(-1000, 1000))):
            lines.append(f"let {name}:{value_type} = {literal}")
            values.append((name, value_type, literal))
        lines.append("let yes:bool = true")
        lines.append("let no:bool = false")
        values.extend((("yes", "bool", True), ("no", "bool", False)))

        for step in range(8):
            name = f"v{step}"
            integers = [value for value in values if value[1] == value_type]
            booleans = [value for value in values if value[1] == "bool"]
            kind = rng.choice(("arith", "compare", "select"))
            if kind == "arith":
                left, right = rng.sample(integers, 2)
                op = rng.choice(("arith.add", "arith.sub", "arith.mul"))
                calculated = {"arith.add": left[2] + right[2], "arith.sub": left[2] - right[2], "arith.mul": left[2] * right[2]}[op]
                if not RANGES[value_type][0] <= calculated <= RANGES[value_type][1]:
                    left, right = integers[0], integers[1]
                    op, calculated = "arith.sub", left[2] - right[2]
                lines.append(f"let {name}:{value_type} = {op} {left[0]} {right[0]}")
                values.append((name, value_type, calculated))
            elif kind == "compare":
                left, right = rng.sample(integers, 2)
                op = rng.choice(("cmp.eq", "cmp.lt"))
                calculated = left[2] == right[2] if op == "cmp.eq" else left[2] < right[2]
                lines.append(f"let {name}:bool = {op} {left[0]} {right[0]}")
                values.append((name, "bool", calculated))
            else:
                condition = rng.choice(booleans)
                left, right = rng.sample(integers, 2)
                selected = left[2] if condition[2] else right[2]
                lines.append(f"let {name}:{left[1]} = value.select {condition[0]} {left[0]} {right[0]}")
                values.append((name, left[1], selected))
        returned = rng.choice(values)
        lines.append(f"return {returned[0]}")
        source = "\n".join(lines) + "\n"
        try:
            module = compile_g(source, source_name=f"generated-g-{index}")
            canonical = format_g(module)
            if format_g(compile_g(canonical)) != canonical:
                raise RuntimeError("non-idempotent formatter")
        except ValueError as error:
            raise RuntimeError(f"generated program {index} invalid: {error}\n{source}") from error
        programs.append(GeneratedProgram(f"g_{index:04d}.module.json", source, module))
    return programs


def run_campaign(seed: int = 0xA11CDB05, count: int = 200) -> dict[str, Any]:
    programs = generate_programs(seed, count)
    python_results = {program.name: execute_module(program.module).as_dict() for program in programs}
    python_maps = {
        program.name.replace(".module.json", ".ailig"): compile_g_with_source_map(
            program.source, source_name=program.name.replace(".module.json", ".ailig")
        )[1]
        for program in programs
    }
    with tempfile.TemporaryDirectory(prefix="ailig-g-fuzz-") as directory:
        root = Path(directory)
        for program in programs:
            (root / program.name).write_text(json.dumps(program.module, ensure_ascii=False), encoding="utf-8")
            (root / program.name.replace(".module.json", ".ailig")).write_text(program.source, encoding="utf-8")
        compiled = subprocess.run(["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST), "--", "compile-g-batch", str(root)], capture_output=True, text=True, encoding="utf-8", check=False)
        if compiled.returncode != 0:
            raise RuntimeError(compiled.stderr.strip() or compiled.stdout.strip())
        rust_modules = {record["file"]: record["module"] for record in map(json.loads, compiled.stdout.splitlines()) if record["success"]}
        mapped = subprocess.run(["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST), "--", "compile-g-map-batch", str(root)], capture_output=True, text=True, encoding="utf-8", check=False)
        if mapped.returncode != 0:
            raise RuntimeError(mapped.stderr.strip() or mapped.stdout.strip())
        rust_maps = {record["file"]: record["source_map"] for record in map(json.loads, mapped.stdout.splitlines()) if record["success"]}
        completed = subprocess.run(["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST), "--", "execute-batch", str(root)], capture_output=True, text=True, encoding="utf-8", check=False)
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
        rust_results = {record["file"]: record["result"] for record in map(json.loads, completed.stdout.splitlines())}
    parser_disagreements = []
    for program in programs:
        rust_name = program.name.replace(".module.json", ".ailig")
        rust_module = rust_modules.get(rust_name)
        python_module = copy.deepcopy(program.module)
        if rust_module is not None:
            rust_module = copy.deepcopy(rust_module)
            rust_module["provenance"]["source"] = "<normalized>"
        python_module["provenance"]["source"] = "<normalized>"
        if rust_module != python_module:
            parser_disagreements.append(program.name)
    disagreements = [name for name, result in python_results.items() if rust_results.get(name) != result]
    source_map_disagreements = [name for name, source_map in python_maps.items() if rust_maps.get(name) != source_map]
    return {"schema": "ailig.g-fuzz/0.1", "seed": seed, "cases": count, "round_trips": count, "parser_disagreements": parser_disagreements, "source_map_disagreements": source_map_disagreements, "execution_disagreements": disagreements, "passed": not parser_disagreements and not source_map_disagreements and not disagreements}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate AILIG-G programs and compare Python/Rust execution")
    parser.add_argument("--seed", type=lambda value: int(value, 0), default=0xA11CDB05)
    parser.add_argument("--cases", type=int, default=200)
    args = parser.parse_args(argv)
    try:
        report = run_campaign(args.seed, args.cases)
    except (OSError, RuntimeError, ValueError) as error:
        print(json.dumps({"schema": "ailig.g-fuzz/0.1", "passed": False, "error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
