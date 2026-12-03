"""Deterministic, effect-free reference interpreter for AILIG 0.1."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ailig.validator import ValidationError, canonical_hash, load_json, validate_module


INTEGER_RANGES = {
    "i32": (-(2**31), 2**31 - 1),
    "i64": (-(2**63), 2**63 - 1),
}


class ExecutionError(RuntimeError):
    def __init__(self, operation: str, message: str):
        self.operation = operation
        self.message = message
        super().__init__(f"{operation}: {message}")


@dataclass(frozen=True)
class TypedValue:
    type: str
    value: Any


@dataclass(frozen=True)
class ExecutionResult:
    module: str
    module_hash: str
    entrypoint: str
    result: TypedValue
    trace: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": "ailig.execution/0.1",
            "module": self.module,
            "module_hash": self.module_hash,
            "entrypoint": self.entrypoint,
            "result": {"type": self.result.type, "value": self.result.value},
            "trace": list(self.trace),
            "effects": [],
        }


def _checked_integer(value: Any, value_type: str, operation: str) -> int:
    if value_type not in INTEGER_RANGES:
        raise ExecutionError(operation, f"unsupported integer type {value_type}")
    if isinstance(value, bool) or not isinstance(value, int):
        raise ExecutionError(operation, f"expected {value_type} integer literal")
    minimum, maximum = INTEGER_RANGES[value_type]
    if not minimum <= value <= maximum:
        raise ExecutionError(operation, f"{value_type} overflow: {value}")
    return value


def execute_module(module: Any, entrypoint: str | None = None) -> ExecutionResult:
    validate_module(module)
    if module["profile"] != "pure":
        raise ExecutionError(module["module"], "reference interpreter accepts only profile pure")
    entries = module["entrypoints"]
    if entrypoint is None:
        if len(entries) != 1:
            raise ExecutionError(module["module"], "entrypoint is required when the module declares multiple entries")
        entrypoint = entries[0]
    if entrypoint not in entries:
        raise ExecutionError(entrypoint, "is not a declared entrypoint")

    operations = {operation["id"]: operation for operation in module["operations"]}
    if operations[entrypoint]["op"] != "result.return":
        raise ExecutionError(entrypoint, "entrypoint must use result.return")
    cache: dict[str, dict[str, TypedValue]] = {}
    visiting: set[str] = set()
    trace: list[str] = []

    def resolve_port(port: dict[str, Any], consumer: str) -> TypedValue:
        if "from" in port:
            source = evaluate(port["from"])
            if port["name"] not in source:
                raise ExecutionError(consumer, f"source {port['from']} has no output {port['name']}")
            value = source[port["name"]]
            if value.type != port["type"]:
                raise ExecutionError(consumer, f"source type {value.type} differs from {port['type']}")
            return value
        if "value" not in port:
            raise ExecutionError(consumer, f"input {port['name']} has no source or literal")
        if port["type"] in INTEGER_RANGES:
            return TypedValue(port["type"], _checked_integer(port["value"], port["type"], consumer))
        return TypedValue(port["type"], port["value"])

    def evaluate(operation_id: str) -> dict[str, TypedValue]:
        if operation_id in cache:
            return cache[operation_id]
        if operation_id in visiting:
            raise ExecutionError(operation_id, "dependency cycle detected")
        operation = operations.get(operation_id)
        if operation is None:
            raise ExecutionError(operation_id, "unknown operation")
        visiting.add(operation_id)
        try:
            op = operation["op"]
            if op == "const.int":
                output = operation["outputs"][0]
                result = {
                    output["name"]: TypedValue(
                        output["type"],
                        _checked_integer(output["value"], output["type"], operation_id),
                    )
                }
            elif op == "const.bool":
                output = operation["outputs"][0]
                result = {output["name"]: TypedValue("bool", output["value"])}
            elif op in {"arith.add", "arith.sub", "arith.mul"}:
                left = resolve_port(operation["inputs"][0], operation_id)
                right = resolve_port(operation["inputs"][1], operation_id)
                output = operation["outputs"][0]
                if left.type != right.type or left.type != output["type"]:
                    raise ExecutionError(operation_id, f"{op} types differ")
                if op == "arith.add":
                    raw = left.value + right.value
                elif op == "arith.sub":
                    raw = left.value - right.value
                else:
                    raw = left.value * right.value
                total = _checked_integer(raw, output["type"], operation_id)
                result = {output["name"]: TypedValue(output["type"], total)}
            elif op in {"cmp.eq", "cmp.lt"}:
                left = resolve_port(operation["inputs"][0], operation_id)
                right = resolve_port(operation["inputs"][1], operation_id)
                output = operation["outputs"][0]
                if left.type != right.type or left.type not in INTEGER_RANGES or output["type"] != "bool":
                    raise ExecutionError(operation_id, f"{op} types differ")
                compared = left.value == right.value if op == "cmp.eq" else left.value < right.value
                result = {output["name"]: TypedValue("bool", compared)}
            elif op == "value.select":
                condition = resolve_port(operation["inputs"][0], operation_id)
                when_true = resolve_port(operation["inputs"][1], operation_id)
                when_false = resolve_port(operation["inputs"][2], operation_id)
                output = operation["outputs"][0]
                if condition.type != "bool" or not isinstance(condition.value, bool):
                    raise ExecutionError(operation_id, "value.select condition must be bool")
                if when_true.type != when_false.type or output["type"] != when_true.type:
                    raise ExecutionError(operation_id, "value.select alternative types differ")
                selected = when_true if condition.value else when_false
                result = {output["name"]: TypedValue(output["type"], selected.value)}
            elif op == "result.return":
                returned = resolve_port(operation["inputs"][0], operation_id)
                result = {"$return": returned}
            else:
                raise ExecutionError(operation_id, f"operation {op} is not executable in pure 0.1")
            cache[operation_id] = result
            trace.append(operation_id)
            return result
        finally:
            visiting.remove(operation_id)

    outputs = evaluate(entrypoint)
    return ExecutionResult(
        module=module["module"],
        module_hash=canonical_hash(module),
        entrypoint=entrypoint,
        result=outputs["$return"],
        trace=tuple(trace),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Execute an effect-free AILIG 0.1 module")
    parser.add_argument("path", type=Path)
    parser.add_argument("--entrypoint")
    args = parser.parse_args(argv)
    try:
        result = execute_module(load_json(args.path), args.entrypoint)
    except (OSError, json.JSONDecodeError, ValidationError, ExecutionError) as error:
        print(json.dumps({"error": str(error), "executed": False}, ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
