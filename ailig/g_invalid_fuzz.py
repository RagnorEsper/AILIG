"""Deterministic mutation campaign for fail-closed AILIG-G parsing diagnostics."""

from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from ailig.g_fuzz import generate_programs
from ailig.g_parser import GSyntaxError, compile_g
from ailig.validator import ValidationError, canonical_hash


RUST_MANIFEST = Path(__file__).with_name("validator-rs") / "Cargo.toml"


def _mutate(source: str, rng: random.Random) -> str:
    lines = source.splitlines()
    strategy = rng.randrange(6)
    if strategy == 0 and lines:
        del lines[rng.randrange(len(lines))]
    elif strategy == 1 and lines:
        index = rng.randrange(len(lines))
        lines.insert(index, lines[index])
    elif strategy == 2 and lines:
        index = rng.randrange(len(lines))
        lines[index] += rng.choice((" ?", " extra", " =", " @"))
    elif strategy == 3:
        lines.insert(rng.randrange(len(lines) + 1), rng.choice(("unknown statement", "return missing", "let BAD:i32 = 1")))
    elif strategy == 4 and lines:
        index = rng.randrange(len(lines))
        text = lines[index]
        if text:
            position = rng.randrange(len(text))
            lines[index] = text[:position] + rng.choice(("@", "!", "?", "ç")) + text[position + 1 :]
    elif lines:
        lines = lines[: rng.randrange(len(lines) + 1)]
    return "\n".join(lines) + "\n"


def _outcome(source: str) -> tuple[str, Any]:
    try:
        module = compile_g(source, source_name="invalid-fuzz")
    except GSyntaxError as error:
        return "diagnostic", error.as_dict()
    except ValidationError as error:
        return "diagnostic", {
            "schema": "ailig.diagnostic/0.1",
            "phase": "cir-validation",
            "code": "validation_error",
            "path": error.path,
            "message": error.message,
        }
    return "valid", canonical_hash(module)


def run_campaign(seed: int = 0xBAD_A11C, count: int = 1000) -> dict[str, Any]:
    if count < 1:
        raise ValueError("count must be positive")
    rng = random.Random(seed)
    bases = generate_programs(seed ^ 0xCDB05, min(50, count))
    sources = [_mutate(bases[index % len(bases)].source, rng) for index in range(count)]
    outcomes: Counter[str] = Counter()
    codes: Counter[str] = Counter()
    nondeterministic = []
    python_results = []
    for index, source in enumerate(sources):
        first = _outcome(source)
        second = _outcome(source)
        if first != second:
            nondeterministic.append(index)
        outcomes[first[0]] += 1
        if first[0] == "diagnostic":
            codes[first[1]["code"]] += 1
        python_results.append(first)

    with tempfile.TemporaryDirectory(prefix="ailig-invalid-") as directory:
        root = Path(directory)
        for index, source in enumerate(sources):
            (root / f"case-{index:04d}.ailig").write_text(source, encoding="utf-8")

        def rust_campaign() -> list[dict[str, Any]]:
            completed = subprocess.run(
                ["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST), "--", "compile-g-batch", str(root)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            if completed.returncode != 0:
                raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
            return [json.loads(line) for line in completed.stdout.splitlines()]

        rust_first = rust_campaign()
        rust_second = rust_campaign()

    rust_nondeterministic = [index for index, pair in enumerate(zip(rust_first, rust_second, strict=True)) if pair[0] != pair[1]]
    classification_disagreements = []
    diagnostic_disagreements = []
    for index, (python_result, rust_result) in enumerate(zip(python_results, rust_first, strict=True)):
        rust_kind = "valid" if rust_result["success"] else "diagnostic"
        if python_result[0] != rust_kind:
            classification_disagreements.append(index)
        elif rust_kind == "diagnostic":
            python_diagnostic = python_result[1]
            rust_diagnostic = rust_result["diagnostic"]
            if (
                python_diagnostic["code"],
                python_diagnostic.get("line"),
                python_diagnostic.get("column"),
                python_diagnostic.get("end_column"),
            ) != (
                rust_diagnostic["code"],
                rust_diagnostic.get("line"),
                rust_diagnostic.get("column"),
                rust_diagnostic.get("end_column"),
            ):
                diagnostic_disagreements.append(index)
    return {
        "schema": "ailig.g-invalid-fuzz/0.1",
        "seed": seed,
        "cases": count,
        "outcomes": dict(sorted(outcomes.items())),
        "diagnostic_codes": dict(sorted(codes.items())),
        "nondeterministic": nondeterministic,
        "rust_nondeterministic": rust_nondeterministic,
        "classification_disagreements": classification_disagreements,
        "diagnostic_disagreements": diagnostic_disagreements,
        "passed": not nondeterministic and not rust_nondeterministic and not classification_disagreements and not diagnostic_disagreements and outcomes["diagnostic"] > 0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mutate AILIG-G and require deterministic structured failures")
    parser.add_argument("--seed", type=lambda value: int(value, 0), default=0xBAD_A11C)
    parser.add_argument("--cases", type=int, default=1000)
    args = parser.parse_args(argv)
    try:
        report = run_campaign(args.seed, args.cases)
    except (RuntimeError, ValueError) as error:
        print(json.dumps({"schema": "ailig.g-invalid-fuzz/0.1", "passed": False, "error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
