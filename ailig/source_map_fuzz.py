"""Deterministic differential mutations for source-map/module bindings."""

from __future__ import annotations

import argparse
import copy
import json
import random
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from ailig.g_fuzz import generate_programs
from ailig.g_parser import compile_g_with_source_map
from ailig.validator import ValidationError, validate_source_map


RUST_MANIFEST = Path(__file__).with_name("validator-rs") / "Cargo.toml"


def _mutate(source_map: dict[str, Any], strategy: int) -> dict[str, Any]:
    value = copy.deepcopy(source_map)
    if strategy == 0:
        value["module_sha256"] = "0" * 64
    elif strategy == 1 and len(value["operations"]) > 1:
        value["operations"][0], value["operations"][1] = value["operations"][1], value["operations"][0]
    elif strategy == 2:
        value["operations"].pop()
    elif strategy == 3:
        value["operations"].append(copy.deepcopy(value["operations"][0]))
    elif strategy == 4:
        value["operations"][0]["statement"]["column"] = 0
    elif strategy == 5:
        value["operations"][0]["statement"]["end_column"] = 1
        value["operations"][0]["statement"]["column"] = 2
    elif strategy == 6:
        value["operations"][0]["operation_id"] = "missing"
    elif strategy == 7:
        value["unexpected"] = True
    else:
        value["source"] = value["source"] + ".relocated"
    return value


def run_campaign(seed: int = 0x50A4CE, count: int = 200) -> dict[str, Any]:
    if count < 1:
        raise ValueError("count must be positive")
    rng = random.Random(seed)
    programs = generate_programs(seed ^ 0xA11C, min(25, count))
    cases = []
    for index in range(count):
        program = programs[index % len(programs)]
        module, source_map = compile_g_with_source_map(program.source, source_name=f"case-{index:04d}.ailig")
        mutated = _mutate(source_map, rng.randrange(10))
        try:
            validate_source_map(mutated, module)
            expected = True
        except ValidationError:
            expected = False
        cases.append((module, mutated, expected))

    with tempfile.TemporaryDirectory(prefix="ailig-source-map-") as directory:
        root = Path(directory)
        for index, (module, source_map, _) in enumerate(cases):
            (root / f"case-{index:04d}.module.json").write_text(json.dumps(module, ensure_ascii=False), encoding="utf-8")
            (root / f"case-{index:04d}.source-map.json").write_text(json.dumps(source_map, ensure_ascii=False), encoding="utf-8")
        completed = subprocess.run(
            ["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST), "--", "source-map-binding-batch", str(root)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
        rust = [json.loads(line)["valid"] for line in completed.stdout.splitlines()]
    disagreements = [index for index, (case, actual) in enumerate(zip(cases, rust, strict=True)) if case[2] != actual]
    accepted = sum(case[2] for case in cases)
    return {
        "schema": "ailig.source-map-fuzz/0.1",
        "seed": seed,
        "cases": count,
        "accepted": accepted,
        "rejected": count - accepted,
        "disagreements": disagreements,
        "passed": not disagreements and accepted > 0 and accepted < count,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=lambda value: int(value, 0), default=0x50A4CE)
    parser.add_argument("--cases", type=int, default=200)
    args = parser.parse_args()
    report = run_campaign(args.seed, args.cases)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
