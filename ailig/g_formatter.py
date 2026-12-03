"""Canonical formatter for the AILIG-CIR subset representable by minimal AILIG-G."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ailig.registry import operation_rule
from ailig.validator import load_json, validate_module


class GFormatError(ValueError):
    pass


def format_g(module: dict[str, Any]) -> str:
    validate_module(module)
    if module["profile"] != "pure" or module["capabilities"]:
        raise GFormatError("minimal AILIG-G formats only capability-free pure modules")
    if module["entrypoints"] != ["return"]:
        raise GFormatError("minimal AILIG-G requires the single entrypoint 'return'")

    producer_values: dict[str, str] = {}
    lines = ["ailig 0.1", f"module {module['module']}", "profile pure", ""]
    returned = False
    for operation in module["operations"]:
        op = operation["op"]
        rule = operation_rule(op)
        if rule in {"const_integer", "const_bool"}:
            output = operation["outputs"][0]
            literal = output["value"]
            rendered = str(literal).lower() if isinstance(literal, bool) else str(literal)
            lines.append(f"let {output['name']}:{output['type']} = {rendered}")
            producer_values[operation["id"]] = output["name"]
        elif rule in {"binary_same_integer", "binary_integer_compare", "select"}:
            output = operation["outputs"][0]
            arguments = []
            for port in operation["inputs"]:
                source = port.get("from")
                if source not in producer_values:
                    raise GFormatError(f"operation {operation['id']} is not in topological order")
                arguments.append(producer_values[source])
            lines.append(f"let {output['name']}:{output['type']} = {op} {' '.join(arguments)}")
            producer_values[operation["id"]] = output["name"]
        elif rule == "return":
            if operation["id"] != "return" or returned:
                raise GFormatError("minimal AILIG-G requires one return operation named 'return'")
            source = operation["inputs"][0].get("from")
            if source not in producer_values:
                raise GFormatError("return source is unavailable")
            lines.append(f"return {producer_values[source]}")
            returned = True
        else:
            raise GFormatError(f"operation {op} is not representable in minimal AILIG-G")
    if not returned:
        raise GFormatError("missing return")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Format a pure AILIG-CIR module as canonical minimal AILIG-G")
    parser.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    try:
        module = load_json(args.path)
        print(format_g(module), end="")
    except (OSError, json.JSONDecodeError, ValueError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
