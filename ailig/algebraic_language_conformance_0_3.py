"""Executable source-level conformance gate for AILIG structural and algebraic values 0.3."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any

from ailig.g_structured_parser_0_3 import (
    compile_g_structured_0_3,
    format_g_structured_0_3,
    parse_structured_type_0_3,
)
from ailig.g_structured_source_map_0_3 import (
    build_g_structured_source_map_0_3,
    validate_g_structured_source_map_0_3,
)
from ailig.g_structured_transaction_0_3 import run_g_structured_transaction_0_3
from ailig.structured_linked_execution_limits_0_3 import (
    build_structured_linked_execution_limits_0_3,
)
from ailig.validator import ValidationError, canonical_hash

ROOT = Path(__file__).resolve().parent
VECTORS_PATH = ROOT / "conformance" / "algebraic_language_0_3.json"
VECTOR_SCHEMA = "ailig.algebraic-language-conformance-vectors/0.3"
EVALUATION_SCHEMA = "ailig.algebraic-language-conformance-evaluation/0.3"
REQUIRED_LAYERS = [
    "ailig-g",
    "cir",
    "descriptor",
    "execution",
    "formatter",
    "source-map",
    "python",
    "rust",
]


def _self_hash(value: dict[str, Any], field: str) -> str:
    payload = deepcopy(value)
    payload.pop(field, None)
    return canonical_hash(payload)


def load_and_validate_algebraic_language_vectors_0_3(
    path: Path = VECTORS_PATH,
) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    expected = {
        "schema",
        "required_layers",
        "source_name",
        "source",
        "nested_type",
        "cases",
        "vectors_sha256",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "invalid algebraic language vector fields")
    if value["schema"] != VECTOR_SCHEMA:
        raise ValidationError("$.schema", "unexpected algebraic language schema")
    if value["required_layers"] != REQUIRED_LAYERS:
        raise ValidationError(
            "$.required_layers", "required layers must be exact and ordered"
        )
    if value["vectors_sha256"] != _self_hash(value, "vectors_sha256"):
        raise ValidationError("$.vectors_sha256", "canonical hash mismatch")
    for field in ("source_name", "source", "nested_type"):
        if not isinstance(value[field], str) or not value[field]:
            raise ValidationError(f"$.{field}", "expected non-empty string")
    cases = value["cases"]
    if not isinstance(cases, list) or len(cases) != 2:
        raise ValidationError("$.cases", "expected none and pipeline cases")
    identifiers = []
    entrypoints = set()
    for index, case in enumerate(cases):
        case_path = f"$.cases[{index}]"
        if not isinstance(case, dict) or set(case) != {
            "id",
            "entrypoint",
            "arguments",
            "expected",
            "expected_trace_ops",
        }:
            raise ValidationError(case_path, "invalid case fields")
        if not all(
            isinstance(case[field], str) and case[field]
            for field in ("id", "entrypoint")
        ):
            raise ValidationError(case_path, "id and entrypoint must be strings")
        if not isinstance(case["arguments"], list):
            raise ValidationError(f"{case_path}.arguments", "expected array")
        for argument_index, argument in enumerate(case["arguments"]):
            if (
                not isinstance(argument, dict)
                or set(argument) != {"type", "value"}
                or argument["type"] not in {"bool", "u64"}
            ):
                raise ValidationError(
                    f"{case_path}.arguments[{argument_index}]",
                    "invalid typed source argument",
                )
        trace = case["expected_trace_ops"]
        if (
            not isinstance(trace, list)
            or not trace
            or not all(isinstance(item, str) and item for item in trace)
        ):
            raise ValidationError(
                f"{case_path}.expected_trace_ops",
                "expected non-empty operation array",
            )
        identifiers.append(case["id"])
        entrypoints.add(case["entrypoint"])
    if identifiers != sorted(set(identifiers)):
        raise ValidationError("$.cases[*].id", "case ids must be sorted and unique")
    if entrypoints != {"make-none", "pipeline"}:
        raise ValidationError("$.cases", "cases must cover both entrypoints")
    return value


def _run_json(command: list[str]) -> tuple[int, Any]:
    process = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8"
    )
    try:
        value = json.loads(process.stdout) if process.stdout.strip() else None
    except json.JSONDecodeError:
        value = None
    return process.returncode, value


def evaluate_algebraic_language_conformance_0_3(
    rust_binary: Path | None = None,
    path: Path = VECTORS_PATH,
) -> dict[str, Any]:
    vectors = load_and_validate_algebraic_language_vectors_0_3(path)
    source = vectors["source"]
    source_name = vectors["source_name"]
    blockers: list[str] = []

    interface, bodies, linked = compile_g_structured_0_3(source)
    formatted = format_g_structured_0_3(source)
    if format_g_structured_0_3(formatted) != formatted:
        blockers.append("python-formatter-not-idempotent")
    source_map = build_g_structured_source_map_0_3(source, source_name)
    validate_g_structured_source_map_0_3(source_map, source)

    nested = parse_structured_type_0_3(vectors["nested_type"], 1)
    record = nested.get("value", {})
    fields = record.get("fields", []) if isinstance(record, dict) else []
    nested_valid = (
        nested.get("kind") == "option"
        and record.get("kind") == "record"
        and len(fields) == 2
        and fields[0].get("name") == "items"
        and fields[0].get("type", {}).get("kind") == "array"
        and fields[0]["type"].get("length") == 3
        and fields[1].get("name") == "status"
        and fields[1].get("type", {}).get("kind") == "variant"
    )
    if not nested_valid:
        blockers.append("python-nested-algebraic-projection")

    primitive_ids = {
        item["type"]["name"]: item["type_sha256"]
        for item in interface["types"]
        if item["type"].get("kind") == "primitive"
    }
    limits = build_structured_linked_execution_limits_0_3(
        16, 100, 100, 64, 256
    )
    results = []
    python_transactions: dict[str, dict[str, Any]] = {}
    for case in vectors["cases"]:
        arguments = [
            {
                "type_sha256": primitive_ids[argument["type"]],
                "value": argument["value"],
            }
            for argument in case["arguments"]
        ]
        transaction = run_g_structured_transaction_0_3(
            source,
            source_name,
            case["entrypoint"],
            arguments,
            limits,
        )
        python_transactions[case["id"]] = transaction
        receipt = transaction.get("execution", {}).get("receipt")
        trace_ops = (
            []
            if not isinstance(receipt, dict)
            else [item["op"] for item in receipt["trace"] if "op" in item]
        )
        passed = (
            transaction["status"] == "succeeded"
            and isinstance(receipt, dict)
            and receipt["result"]["value"] == case["expected"]
            and trace_ops == case["expected_trace_ops"]
        )
        if not passed:
            blockers.append(f"python-case:{case['id']}")
        results.append(
            {
                "id": case["id"],
                "passed": passed,
                "transaction_sha256": transaction["transaction_sha256"],
            }
        )

    rust_parity = False
    if rust_binary is None or not rust_binary.exists():
        blockers.append("rust-binary-unavailable")
    else:
        try:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source_path = root / "algebraic.ailig"
                source_path.write_bytes(source.encode("utf-8"))
                expected_compiled = {
                    "interface": interface,
                    "bodies": bodies,
                    "linked": linked,
                }
                code, compiled = _run_json(
                    [
                        str(rust_binary),
                        "compile-g-structured-0.3",
                        str(source_path),
                    ]
                )
                if code != 0 or compiled != expected_compiled:
                    blockers.append("rust-compile-parity")
                formatted_process = subprocess.run(
                    [
                        str(rust_binary),
                        "format-g-structured-0.3",
                        str(source_path),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                if (
                    formatted_process.returncode != 0
                    or formatted_process.stdout != formatted
                ):
                    blockers.append("rust-formatter-parity")
                code, mapped = _run_json(
                    [
                        str(rust_binary),
                        "map-g-structured-0.3",
                        str(source_path),
                        source_name,
                    ]
                )
                if code != 0 or mapped != source_map:
                    blockers.append("rust-source-map-parity")
                limits_path = root / "limits.json"
                limits_path.write_text(json.dumps(limits), encoding="utf-8")
                for case in vectors["cases"]:
                    arguments = [
                        {
                            "type_sha256": primitive_ids[argument["type"]],
                            "value": argument["value"],
                        }
                        for argument in case["arguments"]
                    ]
                    arguments_path = root / f"{case['id']}.json"
                    arguments_path.write_text(
                        json.dumps(arguments), encoding="utf-8"
                    )
                    code, transaction = _run_json(
                        [
                            str(rust_binary),
                            "run-g-structured-transaction-0.3",
                            str(source_path),
                            source_name,
                            case["entrypoint"],
                            str(arguments_path),
                            str(limits_path),
                        ]
                    )
                    if (
                        code != 0
                        or transaction != python_transactions[case["id"]]
                    ):
                        blockers.append(
                            f"rust-transaction-parity:{case['id']}"
                        )
                rust_parity = not any(
                    blocker.startswith("rust-") for blocker in blockers
                )
        except OSError:
            blockers.append("rust-execution-unavailable")

    unsigned = {
        "schema": EVALUATION_SCHEMA,
        "vectors_sha256": vectors["vectors_sha256"],
        "decision": "ready" if not blockers else "blocked",
        "blockers": blockers,
        "python_projection_sha256": canonical_hash(
            {"interface": interface, "bodies": bodies, "linked": linked}
        ),
        "formatted_sha256": hashlib.sha256(
            formatted.encode("utf-8")
        ).hexdigest(),
        "source_map_sha256": canonical_hash(source_map),
        "rust_parity": rust_parity,
        "results": results,
    }
    return {**unsigned, "evaluation_sha256": canonical_hash(unsigned)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate algebraic AILIG-G source conformance"
    )
    parser.add_argument("--rust-binary", type=Path)
    parser.add_argument("--print", dest="print_evaluation", action="store_true")
    args = parser.parse_args(argv)
    evaluation = evaluate_algebraic_language_conformance_0_3(
        args.rust_binary
    )
    if args.print_evaluation:
        print(json.dumps(evaluation, ensure_ascii=False, indent=2))
    else:
        print(
            "algebraic-language-conformance "
            f"decision={evaluation['decision']} "
            f"vectors={evaluation['vectors_sha256']} "
            f"evaluation={evaluation['evaluation_sha256']}"
        )
    return 0 if evaluation["decision"] == "ready" else 1


if __name__ == "__main__":
    raise SystemExit(main())
