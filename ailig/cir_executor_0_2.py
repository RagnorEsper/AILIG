"""Deterministic interpreter for the effect-free AILIG CIR 0.2 core."""
from __future__ import annotations

from typing import Any

from ailig.validator import canonical_hash, validate_typed_execution_receipt, validate_typed_function_body


def _bounds(name: str) -> tuple[int, int]:
    signed = name.startswith("i")
    bits = int(name[1:])
    minimum = -(2 ** (bits - 1)) if signed else 0
    maximum = 2 ** (bits - int(signed)) - 1
    return max(minimum, -(2**63)), min(maximum, 2**64 - 1)


def execute_typed_function_body(
    body: dict[str, Any], arguments: list[dict[str, Any]]
) -> dict[str, Any]:
    validate_typed_function_body(body)
    interface = body["interface"]
    descriptors = {
        descriptor["type_sha256"]: descriptor["type"] for descriptor in interface["types"]
    }
    if len(arguments) != len(body["parameters"]):
        raise ValueError("argument count differs from body parameters")
    available: dict[str, Any] = {}
    canonical_arguments: list[dict[str, Any]] = []
    for index, (argument, parameter) in enumerate(zip(arguments, body["parameters"])):
        if set(argument) != {"name", "type_sha256", "value"}:
            raise ValueError(f"argument {index} has invalid keys")
        if argument["name"] != parameter["name"] or argument["type_sha256"] != parameter["type_sha256"]:
            raise ValueError(f"argument {index} differs from body parameter")
        node = descriptors[argument["type_sha256"]]
        value = argument["value"]
        if node["kind"] != "primitive":
            raise ValueError(f"argument {index} is not an executable primitive")
        if node["name"] == "bool":
            if not isinstance(value, bool):
                raise ValueError(f"argument {index} must be bool")
        elif node["name"][0] in {"i", "u"}:
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"argument {index} must be integer")
            minimum, maximum = _bounds(node["name"])
            if not minimum <= value <= maximum:
                raise ValueError(f"argument {index} is outside declared width")
        else:
            raise ValueError(f"argument {index} type is not executable")
        available[f"param:{parameter['name']}"] = value
        canonical_arguments.append(dict(argument))

    trace: list[str] = []
    result: dict[str, Any] | None = None
    for operation in body["operations"]:
        trace.append(operation["id"])
        inputs = {
            port["name"]: (
                port["literal"] if "literal" in port else available[port["source"]]
            )
            for port in operation["inputs"]
        }
        opcode = operation["op"]
        if opcode in {"const.int", "const.bool"}:
            value = inputs["literal"]
        elif opcode == "arith.add":
            value = inputs["left"] + inputs["right"]
        elif opcode == "arith.sub":
            value = inputs["left"] - inputs["right"]
        elif opcode == "arith.mul":
            value = inputs["left"] * inputs["right"]
        elif opcode == "cmp.eq":
            value = inputs["left"] == inputs["right"]
        elif opcode == "cmp.lt":
            value = inputs["left"] < inputs["right"]
        elif opcode == "value.select":
            value = inputs["if_true"] if inputs["condition"] else inputs["if_false"]
        else:
            result = {
                "type_sha256": operation["inputs"][0]["type_sha256"],
                "value": inputs["value"],
            }
            continue
        output = operation["outputs"][0]
        node = descriptors[output["type_sha256"]]
        if node["kind"] == "primitive" and node["name"][0] in {"i", "u"}:
            minimum, maximum = _bounds(node["name"])
            if isinstance(value, bool) or not minimum <= value <= maximum:
                raise OverflowError(f"{operation['id']}: checked integer overflow")
        available[f"{operation['id']}:{output['name']}"] = value
    if result is None:
        raise ValueError("validated body did not return")
    unsigned = {
        "schema": "ailig.typed-execution-receipt/0.2",
        "body_sha256": body["body_sha256"],
        "arguments": canonical_arguments,
        "status": "succeeded",
        "result": result,
        "trace": trace,
        "effects": [],
        "read_only": True,
    }
    return validate_typed_execution_receipt(
        {**unsigned, "execution_sha256": canonical_hash(unsigned)}, body=body
    )
