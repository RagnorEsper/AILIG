"""Executable conformance gate for the first AILIG 0.3 pure type freeze."""

from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from ailig.bounded_executor_0_3 import execute_typed_function_body_0_3
from ailig.g_bounded_parser_0_3 import compile_g_bounded_0_3
from ailig.language_type_registry_0_3 import load_language_type_registry_0_3
from ailig.validator import ValidationError, canonical_hash

ROOT = Path(__file__).resolve().parent
VECTORS_PATH = ROOT / "conformance" / "pure_freeze_0_3.json"
REGISTRY_PATH = ROOT / "spec" / "LANGUAGE_TYPE_REGISTRY_0_3.json"
EVIDENCE_PATH = ROOT / "evidence" / "pure_freeze_conformance_0_3.json"
VECTOR_SCHEMA = "ailig.pure-freeze-conformance-vectors/0.3"
EVALUATION_SCHEMA = "ailig.pure-freeze-conformance-evaluation/0.3"
REQUIRED_LAYERS = ["ailig-g", "cir", "descriptor", "execution", "python", "rust"]


def _object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(path, "expected object")
    return value


def _array(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValidationError(path, "expected array")
    return value


def _exact_keys(value: dict[str, Any], path: str, expected: set[str]) -> None:
    if set(value) != expected:
        raise ValidationError(path, f"expected keys {sorted(expected)}")


def _self_hash(value: dict[str, Any], field: str) -> str:
    payload = deepcopy(value)
    payload.pop(field, None)
    return canonical_hash(payload)


def load_and_validate_pure_freeze_vectors_0_3(path: Path = VECTORS_PATH) -> dict[str, Any]:
    value = _object(json.loads(path.read_text(encoding="utf-8")), "$")
    _exact_keys(value, "$", {"schema", "registry", "required_layers", "cases", "exclusions", "vectors_sha256"})
    if value["schema"] != VECTOR_SCHEMA:
        raise ValidationError("$.schema", "unexpected schema")
    if value["registry"] != "ailig.language-type-registry/0.3":
        raise ValidationError("$.registry", "unexpected registry")
    if value["required_layers"] != REQUIRED_LAYERS:
        raise ValidationError("$.required_layers", "required layers must be exact and ordered")
    if value["vectors_sha256"] != _self_hash(value, "vectors_sha256"):
        raise ValidationError("$.vectors_sha256", "canonical hash mismatch")

    registry = load_language_type_registry_0_3(REGISTRY_PATH)
    candidate = registry["freeze_candidate"]
    expected_coverage = {
        f"primitive:{item}" for item in candidate["executable"]["primitive_types"]
    } | {f"constructor:{item}" for item in candidate["executable"]["constructors"]}
    expected_exclusions = {
        "primitive_types": candidate["not_frozen"]["primitive_types"],
        "constructors": candidate["not_frozen"]["constructors"],
    }
    if value["exclusions"] != expected_exclusions:
        raise ValidationError("$.exclusions", "must exactly mirror registry not_frozen partition")

    cases = _array(value["cases"], "$.cases")
    identifiers: set[str] = set()
    coverage: set[str] = set()
    for index, raw in enumerate(cases):
        path_name = f"$.cases[{index}]"
        case = _object(raw, path_name)
        _exact_keys(case, path_name, {"id", "covers", "source", "function", "arguments", "expected"})
        if not isinstance(case["id"], str) or not case["id"] or case["id"] in identifiers:
            raise ValidationError(f"{path_name}.id", "expected unique non-empty id")
        identifiers.add(case["id"])
        covered = _array(case["covers"], f"{path_name}.covers")
        if not covered or not all(isinstance(item, str) for item in covered):
            raise ValidationError(f"{path_name}.covers", "expected non-empty string array")
        coverage.update(covered)
        if not isinstance(case["source"], str) or not case["source"]:
            raise ValidationError(f"{path_name}.source", "expected source")
        if not isinstance(case["function"], str) or not case["function"]:
            raise ValidationError(f"{path_name}.function", "expected function")
        _array(case["arguments"], f"{path_name}.arguments")
        expected = _object(case["expected"], f"{path_name}.expected")
        _exact_keys(expected, f"{path_name}.expected", {"type", "value", "trace_ops"})
        if not isinstance(expected["type"], str):
            raise ValidationError(f"{path_name}.expected.type", "expected type string")
        _array(expected["trace_ops"], f"{path_name}.expected.trace_ops")
    if coverage != expected_coverage:
        raise ValidationError("$.cases[*].covers", "coverage must equal registry executable partition")
    return value


def evaluate_pure_freeze_conformance_0_3(path: Path = VECTORS_PATH) -> dict[str, Any]:
    vectors = load_and_validate_pure_freeze_vectors_0_3(path)
    results: list[dict[str, Any]] = []
    blockers: list[str] = []
    for case in vectors["cases"]:
        try:
            interface, bodies = compile_g_bounded_0_3(case["source"])
            body = bodies[case["function"]]
            receipt = execute_typed_function_body_0_3(body, case["arguments"])
            result_type = next(
                descriptor["type"] for descriptor in interface["types"]
                if descriptor["type_sha256"] == receipt["result"]["type_sha256"]
            )
            actual_type = result_type["name"] if result_type["kind"] == "primitive" else result_type["kind"]
            actual_trace = [entry["operation"] for entry in receipt["trace"]]
            passed = (
                actual_type == case["expected"]["type"]
                and receipt["result"]["value"] == case["expected"]["value"]
                and actual_trace == case["expected"]["trace_ops"]
            )
            if not passed:
                blockers.append(case["id"])
            results.append({
                "id": case["id"], "passed": passed,
                "body_sha256": body["body_sha256"], "receipt_sha256": receipt["receipt_sha256"],
            })
        except Exception as error:  # converted into durable fail-closed evidence
            blockers.append(case["id"])
            results.append({"id": case["id"], "passed": False, "error": f"{type(error).__name__}: {error}"})
    evidence = {
        "schema": EVALUATION_SCHEMA,
        "vectors_sha256": vectors["vectors_sha256"],
        "registry_sha256": canonical_hash(json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))),
        "decision": "ready" if not blockers else "blocked",
        "blockers": blockers,
        "results": results,
    }
    evidence["evaluation_sha256"] = canonical_hash(evidence)
    return evidence


def main() -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    evidence = evaluate_pure_freeze_conformance_0_3()
    text = json.dumps(evidence, ensure_ascii=False, indent=2) + "\n"
    if args.write:
        EVIDENCE_PATH.write_text(text, encoding="utf-8")
    elif not EVIDENCE_PATH.exists() or EVIDENCE_PATH.read_text(encoding="utf-8") != text:
        raise SystemExit("pure freeze conformance evidence is stale")
    if evidence["decision"] != "ready":
        raise SystemExit("pure freeze conformance is blocked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
