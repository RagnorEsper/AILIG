"""Deterministic differential campaign for the Python and Rust AILIG validators."""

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

from ailig.validator import VALIDATORS, ValidationError, load_json


ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / "corpus" / "positive"
RUST_MANIFEST = ROOT / "validator-rs" / "Cargo.toml"


@dataclass(frozen=True)
class Case:
    name: str
    kind: str
    expected: bool
    value: Any


def _base(name: str) -> Any:
    return load_json(CORPUS / name)


def generate_cases() -> list[Case]:
    """Create exactly 100 stable cases without randomness or external state."""
    pure = _base("pure_add.module.json")
    writer = _base("file_writer.module.json")
    sensor = _base("simulated_sensor.module.json")
    patch = _base("replace.patch.json")
    evidence = _base("validated.evidence.json")
    cases: list[Case] = []

    valid_templates = [("module", pure), ("module", writer), ("module", sensor), ("patch", patch), ("evidence", evidence)]
    for index in range(20):
        kind, template = valid_templates[index % len(valid_templates)]
        value = copy.deepcopy(template)
        if kind == "module":
            value["module"] = f"generated.valid_{index}"
            value["provenance"]["source"] = f"differential-valid-{index}"
        elif kind == "patch":
            value["objective"] = f"Valid differential patch {index}"
        else:
            value["id"] = f"evidence.generated_{index}"
        cases.append(Case(f"valid_{index:03d}.{kind}.json", kind, True, value))

    for index in range(80):
        family = index % 20
        variant = index // 20
        kind = "module"
        value = copy.deepcopy(pure)
        value["module"] = f"generated.invalid_{index}"
        value["provenance"]["source"] = f"differential-invalid-{index}"
        if family == 0:
            value["schema"] = "ailig.module/9.9"
        elif family == 1:
            value["module"] = f"Invalid.Upper_{variant}"
        elif family == 2:
            value["profile"] = "omniscient"
        elif family == 3:
            value["capabilities"] = [{"id": "disk", "kind": "filesystem", "rights": ["write"], "resource": "/tmp"}]
        elif family == 4:
            value["operations"] = []
        elif family == 5:
            value["operations"][0]["op"] = "magic.execute"
        elif family == 6:
            value["operations"][1]["id"] = value["operations"][0]["id"]
        elif family == 7:
            value["operations"][0]["outputs"][0]["type"] = "f64"
        elif family == 8:
            value["operations"][2]["inputs"][0]["from"] = "missing"
        elif family == 9:
            value["entrypoints"] = ["missing"]
        elif family == 10:
            value["unknown"] = variant
        elif family == 11:
            value["operations"][0]["outputs"][0]["value"] = 0.5
        elif family == 12:
            value = copy.deepcopy(writer)
            value["module"] = f"generated.invalid_right_{variant}"
            value["capabilities"][0]["rights"] = ["read"]
        elif family == 13:
            value = copy.deepcopy(writer)
            value["module"] = f"generated.missing_effect_{variant}"
            value["operations"][0]["effects"] = []
        elif family == 14:
            kind, value = "patch", copy.deepcopy(patch)
            value["base_hash"] = "A" * 64
        elif family == 15:
            kind, value = "patch", copy.deepcopy(patch)
            value["requested_evidence"] = ["test"]
        elif family == 16:
            kind, value = "patch", copy.deepcopy(patch)
            value["expected_effects"] = ["filesystem.write", "filesystem.write"]
        elif family == 17:
            kind, value = "patch", copy.deepcopy(patch)
            value["requested_evidence"] = ["validate", "validate"]
        elif family == 18:
            kind, value = "evidence", copy.deepcopy(evidence)
            value["id"] = f"evidence.empty_{variant}"
            value["observations"] = []
        else:
            kind, value = "evidence", copy.deepcopy(evidence)
            value["id"] = f"evidence.parents_{variant}"
            value["parents"] = ["evidence.parent", "evidence.parent"]
        cases.append(Case(f"invalid_{index:03d}.{kind}.json", kind, False, value))
    assert len(cases) == 100
    return cases


def python_results(cases: list[Case]) -> dict[str, bool]:
    result: dict[str, bool] = {}
    for case in cases:
        try:
            VALIDATORS[case.kind](case.value)
        except ValidationError:
            result[case.name] = False
        else:
            result[case.name] = True
    return result


def rust_results(cases: list[Case], release: bool = False) -> dict[str, bool]:
    with tempfile.TemporaryDirectory(prefix="ailig-differential-") as directory:
        root = Path(directory)
        for case in cases:
            (root / case.name).write_text(json.dumps(case.value, ensure_ascii=False, indent=2), encoding="utf-8")
        command = ["cargo", "run", "--quiet", "--manifest-path", str(RUST_MANIFEST)]
        if release:
            command.append("--release")
        command.extend(["--", "batch", str(root)])
        completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
        result: dict[str, bool] = {}
        for line in completed.stdout.splitlines():
            record = json.loads(line)
            result[record["file"]] = record["valid"]
        return result


def run_campaign(release: bool = False) -> dict[str, Any]:
    cases = generate_cases()
    python = python_results(cases)
    rust = rust_results(cases, release=release)
    disagreements = []
    expectation_failures = []
    for case in cases:
        py_valid = python.get(case.name)
        rs_valid = rust.get(case.name)
        if py_valid != rs_valid:
            disagreements.append({"case": case.name, "python": py_valid, "rust": rs_valid})
        if py_valid != case.expected or rs_valid != case.expected:
            expectation_failures.append({"case": case.name, "expected": case.expected, "python": py_valid, "rust": rs_valid})
    return {
        "schema": "ailig.differential/0.1",
        "cases": len(cases),
        "valid_expected": sum(case.expected for case in cases),
        "invalid_expected": sum(not case.expected for case in cases),
        "disagreements": disagreements,
        "expectation_failures": expectation_failures,
        "passed": not disagreements and not expectation_failures,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the AILIG Python/Rust differential campaign")
    parser.add_argument("--release", action="store_true", help="use the release Rust validator")
    args = parser.parse_args(argv)
    try:
        report = run_campaign(release=args.release)
    except (OSError, RuntimeError, ValueError, json.JSONDecodeError) as error:
        print(json.dumps({"error": str(error), "passed": False}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
