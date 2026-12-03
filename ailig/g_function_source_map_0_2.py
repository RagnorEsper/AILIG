"""Hash-bound source maps for functional AILIG-G 0.2 modules."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from ailig.g_function_parser_0_2 import FUNCTION, compile_g_function_0_2
from ailig.validator import ValidationError, canonical_hash


LET = re.compile(r"let ([a-z][a-z0-9._-]{0,95}):")


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def validate_g_function_source_map_0_2(
    value: Any,
    *,
    interface: dict[str, Any],
    bodies: dict[str, dict[str, Any]],
    source: str | None = None,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "source", "source_sha256", "module_sha256",
        "functions", "read_only", "source_map_sha256",
    }:
        _fail("$", "functional source map members differ")
    if (
        value["schema"] != "ailig.function-source-map/0.2"
        or value["read_only"] is not True
        or value["module_sha256"] != interface["module_sha256"]
    ):
        _fail("$.module_sha256", "source map differs from interface")
    if source is not None and value["source_sha256"] != hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest():
        _fail("$.source_sha256", "source bytes differ from source map")
    if not isinstance(value["functions"], list):
        _fail("$.functions", "must be an array")
    expected_functions = [function["name"] for function in interface["functions"]]
    if [item.get("function") for item in value["functions"]] != expected_functions:
        _fail("$.functions", "functions differ from interface order")
    for index, item in enumerate(value["functions"]):
        path = f"$.functions[{index}]"
        if not isinstance(item, dict) or set(item) != {
            "function", "body_sha256", "operations"
        }:
            _fail(path, "function map members differ")
        body = bodies.get(item["function"])
        if body is None or item["body_sha256"] != body["body_sha256"]:
            _fail(f"{path}.body_sha256", "function map differs from body")
        if [operation.get("operation_id") for operation in item["operations"]] != [
            operation["id"] for operation in body["operations"]
        ]:
            _fail(f"{path}.operations", "operation order differs from body")
        for operation in item["operations"]:
            if not isinstance(operation, dict) or set(operation) != {
                "operation_id", "line", "column", "end_column"
            } or any(
                isinstance(operation[key], bool)
                or not isinstance(operation[key], int)
                or operation[key] < 1
                for key in ("line", "column", "end_column")
            ) or operation["end_column"] <= operation["column"]:
                _fail(f"{path}.operations", "invalid operation source span")
    unsigned = {
        key: member for key, member in value.items()
        if key != "source_map_sha256"
    }
    if value["source_map_sha256"] != canonical_hash(unsigned):
        _fail("$.source_map_sha256", "functional source map identity mismatch")
    return value


def compile_g_function_with_source_map_0_2(
    source: str,
    *,
    source_name: str = "inline",
) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
    interface, bodies = compile_g_function_0_2(source)
    locations: dict[str, list[dict[str, Any]]] = {}
    current: str | None = None
    for line_number, raw in enumerate(source.splitlines(), 1):
        text = raw.strip()
        if not text or raw.lstrip().startswith("#"):
            continue
        header = FUNCTION.fullmatch(text)
        if header is not None:
            current = header.group(2)
            locations[current] = []
            continue
        if text == "end":
            current = None
            continue
        operation_id: str | None = None
        declaration = LET.match(text)
        if declaration is not None:
            operation_id = declaration.group(1)
        elif text.startswith("return "):
            operation_id = "return"
        if current is not None and operation_id is not None:
            column = len(raw) - len(raw.lstrip()) + 1
            locations[current].append({
                "operation_id": operation_id,
                "line": line_number,
                "column": column,
                "end_column": column + len(text),
            })
    unsigned = {
        "schema": "ailig.function-source-map/0.2",
        "source": source_name,
        "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "module_sha256": interface["module_sha256"],
        "functions": [
            {
                "function": function["name"],
                "body_sha256": bodies[function["name"]]["body_sha256"],
                "operations": locations[function["name"]],
            }
            for function in interface["functions"]
        ],
        "read_only": True,
    }
    source_map = {
        **unsigned,
        "source_map_sha256": canonical_hash(unsigned),
    }
    return interface, bodies, validate_g_function_source_map_0_2(
        source_map, interface=interface, bodies=bodies, source=source
    )
