"""Deterministic execution of bounded AILIG CIR 0.3 SSA bodies."""
from __future__ import annotations

from ailig import float_bounded_0_4 as float_ext
from ailig import systems_integer_0_4 as int_ext
import base64
from typing import Any

from ailig.memory_json_0_4 import equal
from ailig.char_semantics_0_3 import char_to_u32_0_3, compare_char_0_3
from ailig.typed_function_body_0_3 import (
    INTEGER_ARITHMETIC_OPCODES,
    INTEGER_BOUNDS,
    INTEGER_COMPARISON_OPCODES,
    CHAR_COMPARISON_OPCODES,
    INTEGER_CONSTANT_OPCODES,
    _literal,
    execute_integer_binary_0_3,
    validate_typed_function_body_0_3,
)
from ailig.validator import ValidationError, canonical_hash

DEFAULT_MAX_LIVE_CAPACITY_BYTES = 64 * 1024 * 1024


def _capacity(node: dict[str, Any]) -> int:
    if node.get("kind")=="primitive" and node.get("name") in ("f32","f64"):return int(node["name"][1:])//8
    if node["kind"] == "bytes":
        return node["max_bytes"]
    if node["kind"] == "string":
        return node["max_utf8_bytes"]
    if node == {"kind": "primitive", "name": "bool"}:
        return 1
    if node == {"kind": "primitive", "name": "char"}:
        return 4
    if node.get("kind") == "primitive" and node.get("name") in INTEGER_BOUNDS:
        return int(node["name"][1:]) // 8
    raise ValidationError("$.type", "type has no bounded execution width")


def _decode_bytes(value: dict[str, str]) -> bytes:
    encoded = value["bytes"]
    return base64.urlsafe_b64decode(encoded + "=" * ((4 - len(encoded) % 4) % 4))


def _encode_bytes(value: bytes) -> dict[str, str]:
    return {"bytes": base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")}


def _trunc_div_i64(left: int, right: int) -> int:
    """Signed integer division with Rust/C semantics: truncate toward zero."""
    quotient = abs(left) // abs(right)
    return -quotient if (left < 0) != (right < 0) else quotient


def _execute(
    body: dict[str, Any],
    arguments: list[Any],
    max_live_capacity_bytes: int,
) -> dict[str, Any]:
    validate_typed_function_body_0_3(body)
    if isinstance(max_live_capacity_bytes, bool) or not isinstance(max_live_capacity_bytes, int) or not 0 < max_live_capacity_bytes <= 2**63 - 1:
        raise ValidationError("$.limits.max_live_capacity_bytes", "invalid execution limit")
    interface = body["interface"]
    descriptors = {item["type_sha256"]: item["type"] for item in interface["types"]}
    if len(arguments) != len(body["parameters"]):
        raise ValidationError("$.arguments", "argument count differs from parameters")
    values: dict[str, tuple[str, Any]] = {}
    typed_arguments = []
    live = 0
    for index, (argument, parameter) in enumerate(zip(arguments, body["parameters"], strict=True)):
        type_id = parameter["type_sha256"]; node = descriptors[type_id]
        _literal(argument, node, f"$.arguments[{index}]")
        value = argument.copy() if isinstance(argument, dict) else argument
        values[f"param:{parameter['name']}"] = (type_id, value)
        typed_arguments.append({"type_sha256": type_id, "value": value})
        live += _capacity(node)
    peak = live
    if peak > max_live_capacity_bytes:
        raise ValidationError("$.limits", "argument capacity exceeds live memory limit")
    trace = []
    result: dict[str, Any] | None = None
    for operation in body["operations"]:
        opcode = operation["op"]
        inputs = {
            port["name"]: (
                port["literal"] if "literal" in port else values[port["source"]][1]
            )
            for port in operation["inputs"]
        }
        output: Any | None = None
        if opcode in {"const.bytes", "const.string", "const.bool", "const.char"} | INTEGER_CONSTANT_OPCODES | float_ext.CONSTANTS:
            output = inputs["literal"]
        elif opcode in int_ext.OPERATIONS:
            output=int_ext.execute(opcode,inputs)
        elif opcode in float_ext.OPERATIONS:
            output=float_ext.execute(opcode,inputs)
        elif opcode == "bytes.length":
            output = len(_decode_bytes(inputs["value"]))
        elif opcode == "string.byte-length":
            output = len(inputs["value"].encode("utf-8"))
        elif opcode in {"bytes.eq", "string.eq"}:
            output = inputs["left"] == inputs["right"]
        elif opcode == "bytes.concat":
            output = _encode_bytes(_decode_bytes(inputs["left"]) + _decode_bytes(inputs["right"]))
        elif opcode == "string.concat":
            output = inputs["left"] + inputs["right"]
        elif opcode in CHAR_COMPARISON_OPCODES:
            output = compare_char_0_3(opcode, inputs["left"], inputs["right"])
        elif opcode == "char.to-u32":
            output = char_to_u32_0_3(inputs["value"])
        elif opcode in INTEGER_ARITHMETIC_OPCODES | INTEGER_COMPARISON_OPCODES:
            output = execute_integer_binary_0_3(
                opcode,
                inputs["left"],
                inputs["right"],
            )
        elif opcode == "bool.not": output = not inputs["value"]
        elif opcode == "bool.and": output = inputs["left"] and inputs["right"]
        elif opcode == "bool.or": output = inputs["left"] or inputs["right"]
        elif opcode == "value.select": output = inputs["if_true"] if inputs["condition"] else inputs["if_false"]
        elif opcode == "result.return":
            source = operation["inputs"][0]["source"]
            type_id, value = values[source]
            result = {"type_sha256": type_id, "value": value}
        else:
            raise AssertionError(opcode)
        entry: dict[str, Any] = {"operation": operation["id"], "op": opcode}
        if operation["outputs"]:
            type_id = operation["outputs"][0]["type_sha256"]
            node = descriptors[type_id]
            _literal(output, node, f"$.trace.{operation['id']}.value")
            values[f"{operation['id']}:value"] = (type_id, output)
            live += _capacity(node); peak = max(peak, live)
            if peak > max_live_capacity_bytes:
                raise ValidationError("$.limits", "live value capacity exceeds memory limit")
            entry.update({"type_sha256": type_id, "value": output, "live_capacity_bytes": live})
        trace.append(entry)
    if result is None:
        raise AssertionError("validated body did not return")
    unsigned = {
        "schema": "ailig.bounded-execution-receipt/0.3",
        "body_sha256": body["body_sha256"],
        "arguments": typed_arguments,
        "limits": {"max_live_capacity_bytes": max_live_capacity_bytes},
        "usage": {
            "argument_capacity_bytes": sum(_capacity(descriptors[item["type_sha256"]]) for item in typed_arguments),
            "peak_live_capacity_bytes": peak,
        },
        "trace": trace,
        "result": result,
        "read_only": True,
    }
    return {**unsigned, "receipt_sha256": canonical_hash(unsigned)}


def execute_typed_function_body_0_3(
    body: dict[str, Any],
    arguments: list[Any],
    *,
    max_live_capacity_bytes: int = DEFAULT_MAX_LIVE_CAPACITY_BYTES,
) -> dict[str, Any]:
    return validate_bounded_execution_receipt_0_3(
        _execute(body, arguments, max_live_capacity_bytes), body
    )


def validate_bounded_execution_receipt_0_3(
    receipt: Any,
    body: dict[str, Any],
) -> dict[str, Any]:
    if not isinstance(receipt, dict) or set(receipt) != {
        "schema", "body_sha256", "arguments", "limits", "usage", "trace",
        "result", "read_only", "receipt_sha256",
    }:
        raise ValidationError("$", "invalid bounded execution receipt fields")
    if receipt["schema"] != "ailig.bounded-execution-receipt/0.3" or receipt["read_only"] is not True or receipt["body_sha256"] != body.get("body_sha256"):
        raise ValidationError("$.schema", "receipt does not bind the supplied body")
    if not isinstance(receipt["arguments"], list) or any(not isinstance(item, dict) or set(item) != {"type_sha256", "value"} for item in receipt["arguments"]):
        raise ValidationError("$.arguments", "invalid typed arguments")
    if not isinstance(receipt["limits"], dict) or set(receipt["limits"]) != {"max_live_capacity_bytes"}:
        raise ValidationError("$.limits", "invalid receipt limits")
    expected = _execute(
        body,
        [item["value"] for item in receipt["arguments"]],
        receipt["limits"]["max_live_capacity_bytes"],
    )
    if not equal(expected, receipt):
        raise ValidationError("$", "bounded execution receipt mismatch")
    return receipt
