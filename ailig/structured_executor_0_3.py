"""Deterministic passage-block executor for AILIG control flow 0.3."""
from __future__ import annotations

from typing import Any
from ailig import float_bounded_0_4 as float_ext
from ailig import systems_integer_0_4 as int_ext

from ailig.char_semantics_0_3 import char_from_u32_0_3, char_to_u32_0_3, compare_char_0_3
from ailig.structured_control_flow_0_3 import (
    validate_structured_function_body_0_3,
)
from ailig.structured_execution_limits_0_3 import (
    build_structured_execution_limits_0_3,
    validate_structured_execution_limits_0_3,
)
from ailig.validator import ValidationError, canonical_hash
from ailig.typed_function_body_0_3 import (
    INTEGER_ARITHMETIC_OPCODES,
    INTEGER_BOUNDS,
    INTEGER_COMPARISON_OPCODES,
    CHAR_COMPARISON_OPCODES,
    INTEGER_CONSTANT_OPCODES,
    _literal as validate_bounded_literal,
    execute_integer_binary_0_3,
)
from ailig.bounded_executor_0_3 import _capacity as bounded_width, _decode_bytes, _encode_bytes
from ailig.result_value_0_3 import validate_typed_runtime_value_0_3


class StructuredExecutionLimitError(ValueError):
    """A stable resource exhaustion code."""


def validate_structured_execution_receipt_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "body_sha256", "function", "arguments", "result", "trace",
        "effects", "read_only", "execution_sha256",
    }:
        raise ValidationError("$", "structured receipt members differ from contract")
    if (
        value["schema"] != "ailig.structured-execution-receipt/0.3"
        or value["read_only"] is not True
        or value["effects"] != []
        or not isinstance(value["arguments"], list)
        or not isinstance(value["trace"], list)
        or not isinstance(value["result"], dict)
    ):
        raise ValidationError("$.schema", "invalid structured execution receipt")
    if (
        not isinstance(value["body_sha256"], str)
        or len(value["body_sha256"]) != 64
        or not isinstance(value["execution_sha256"], str)
        or len(value["execution_sha256"]) != 64
    ):
        raise ValidationError("$.execution_sha256", "invalid receipt identity")
    unsigned = {
        key: member for key, member in value.items()
        if key != "execution_sha256"
    }
    if value["execution_sha256"] != canonical_hash(unsigned):
        raise ValidationError(
            "$.execution_sha256", "structured receipt identity mismatch"
        )
    return value


def execute_structured_function_body_0_3(
    body: dict[str, Any],
    arguments: list[dict[str, Any]],
    limits: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body = validate_structured_function_body_0_3(body)
    interface = body["interface"]
    descriptors = {
        descriptor["type_sha256"]: descriptor["type"]
        for descriptor in interface["types"]
    }
    limits = validate_structured_execution_limits_0_3(
        limits
        if limits is not None
        else build_structured_execution_limits_0_3(
            1_000_000_000,
            1_000_000_000,
            1_000_000_000,
            1_000_000_000,
        )
    )
    counters = {"operations": 0, "trace": 0}
    from ailig.recursive_graph_0_4 import contains
    if any(contains(node) for node in descriptors.values()):
        raise ValidationError("$.body", "recursive graphs require linked executor")
    blocks = {block["name"]: block for block in body["blocks"]}
    entry = blocks[body["entry_block"]]
    if len(arguments) != len(entry["parameters"]):
        raise ValidationError("$.arguments", "argument count mismatch")

    def scalar(identity: str, value: Any, path: str) -> Any:
        node = descriptors[identity]
        name = node.get("name")
        if name == "bool":
            if not isinstance(value, bool):
                raise ValidationError(path, "expected bool")
        elif name in ("char","f32","f64"):
            validate_bounded_literal(value, node, path)
        elif name in INTEGER_BOUNDS or node.get("kind") in {"bytes", "string"}:
            validate_bounded_literal(value, node, path)
        elif node.get("kind") == "option":
            validate_typed_runtime_value_0_3(value, node, path)
        else:
            raise ValidationError(path, "passage executor does not support this type")
        return value

    def _node_width(node: dict[str, Any]) -> int:
        name = node.get("name")
        if name == "bool":
            return 1
        if name in ("f32","f64"):return int(name[1:])//8
        if name == "char":
            return 4
        if name in INTEGER_BOUNDS:
            return int(name[1:]) // 8
        if node.get("kind") == "option":
            return 1 + _node_width(node["value"])
        return bounded_width(node)

    def width(identity: str) -> int:
        return _node_width(descriptors[identity])

    def check(counter: int, maximum: int, code: str) -> None:
        if counter > maximum:
            raise StructuredExecutionLimitError(code)

    canonical_arguments: list[dict[str, Any]] = []
    values: list[Any] = []
    for index, (argument, parameter) in enumerate(
        zip(arguments, entry["parameters"], strict=True)
    ):
        if (
            not isinstance(argument, dict)
            or set(argument) != {"type_sha256", "value"}
            or argument["type_sha256"] != parameter["type_sha256"]
        ):
            raise ValidationError(
                f"$.arguments[{index}]", "argument type mismatch"
            )
        values.append(
            scalar(
                argument["type_sha256"],
                argument["value"],
                f"$.arguments[{index}].value",
            )
        )
        canonical_arguments.append(dict(argument))
    argument_bytes = sum(
        width(parameter["type_sha256"]) for parameter in entry["parameters"]
    )
    check(
        argument_bytes,
        limits["max_argument_bytes"],
        "argument_bytes_exceeded",
    )

    current = entry
    trace: list[dict[str, Any]] = []
    while True:
        available = {
            f"param:{parameter['name']}": value
            for parameter, value in zip(
                current["parameters"], values, strict=True
            )
        }
        live_bytes = sum(
            width(parameter["type_sha256"])
            for parameter in current["parameters"]
        )
        check(
            live_bytes,
            limits["max_live_value_bytes"],
            "live_value_bytes_exceeded",
        )
        for operation in current["operations"]:
            counters["operations"] += 1
            check(
                counters["operations"],
                limits["max_operations"],
                "operation_budget_exceeded",
            )
            resolved = [
                (
                    available[port["source"]]
                    if "source" in port
                    else port["literal"]
                )
                for port in operation["inputs"]
            ]
            opcode = operation["op"]
            named={port["name"]:resolved[index] for index,port in enumerate(operation["inputs"])}
            if opcode in {"const.int", "const.bool", "const.bytes", "const.string", "const.char"} or opcode in INTEGER_CONSTANT_OPCODES | float_ext.CONSTANTS:
                produced = resolved[0]
            elif opcode in int_ext.OPERATIONS:produced=int_ext.execute(opcode,named)
            elif opcode in float_ext.OPERATIONS:produced=float_ext.execute(opcode,named)
            elif opcode == "arith.add":
                produced = resolved[0] + resolved[1]
            elif opcode == "arith.sub":
                produced = resolved[0] - resolved[1]
            elif opcode == "arith.mul":
                produced = resolved[0] * resolved[1]
            elif opcode == "cmp.eq":
                produced = resolved[0] == resolved[1]
            elif opcode == "cmp.lt":
                produced = resolved[0] < resolved[1]
            elif opcode == "value.select":
                produced = resolved[2] if resolved[0] else resolved[1]
            elif opcode == "bytes.length": produced=len(_decode_bytes(named["value"]))
            elif opcode == "string.byte-length": produced=len(named["value"].encode("utf-8"))
            elif opcode in {"bytes.eq","string.eq"}: produced=named["left"]==named["right"]
            elif opcode == "bytes.concat": produced=_encode_bytes(_decode_bytes(named["left"])+_decode_bytes(named["right"]))
            elif opcode == "string.concat": produced=named["left"]+named["right"]
            elif opcode in CHAR_COMPARISON_OPCODES:
                produced = compare_char_0_3(opcode, named["left"], named["right"])
            elif opcode == "char.to-u32":
                produced = char_to_u32_0_3(named["value"])
            elif opcode == "char.from-u32":
                produced = char_from_u32_0_3(named["value"])
            elif opcode in INTEGER_ARITHMETIC_OPCODES | INTEGER_COMPARISON_OPCODES:
                produced = execute_integer_binary_0_3(
                    opcode,
                    named["left"],
                    named["right"],
                )
            elif opcode=="bool.not": produced=not named["value"]
            elif opcode=="bool.and": produced=named["left"] and named["right"]
            elif opcode=="bool.or": produced=named["left"] or named["right"]
            else:
                raise ValidationError(
                    f"$.blocks.{current['name']}.{operation['id']}",
                    "call.pure requires a linked structured module",
                )
            output = operation["outputs"][0]
            produced = scalar(
                output["type_sha256"],
                produced,
                f"$.blocks.{current['name']}.{operation['id']}",
            )
            available[f"{operation['id']}:{output['name']}"] = produced
            live_bytes += width(output["type_sha256"])
            check(
                live_bytes,
                limits["max_live_value_bytes"],
                "live_value_bytes_exceeded",
            )
            trace.append(
                {
                    "block": current["name"],
                    "operation": operation["id"],
                    "op": opcode,
                }
            )
            counters["trace"] += 1
            check(
                counters["trace"],
                limits["max_trace_entries"],
                "trace_budget_exceeded",
            )
        terminator = current["terminator"]
        kind = terminator["kind"]
        if kind == "return":
            returned = terminator["value"]
            result = {
                "type_sha256": returned["type_sha256"],
                "value": available[returned["source"]],
            }
            trace.append(
                {
                    "block": current["name"],
                    "terminator": "return",
                    "target": None,
                }
            )
            counters["trace"] += 1
            check(
                counters["trace"],
                limits["max_trace_entries"],
                "trace_budget_exceeded",
            )
            break
        if kind == "jump":
            target = terminator["target"]
            edge = terminator["arguments"]
        else:
            selected = bool(available[terminator["condition"]["source"]])
            target = terminator[
                "true_target" if selected else "false_target"
            ]
            edge = terminator[
                "true_arguments" if selected else "false_arguments"
            ]
        trace.append(
            {
                "block": current["name"],
                "terminator": kind,
                "target": target,
            }
        )
        counters["trace"] += 1
        check(
            counters["trace"],
            limits["max_trace_entries"],
            "trace_budget_exceeded",
        )
        values = [available[argument["source"]] for argument in edge]
        current = blocks[target]

    unsigned = {
        "schema": "ailig.structured-execution-receipt/0.3",
        "body_sha256": body["body_sha256"],
        "function": body["function"],
        "arguments": canonical_arguments,
        "result": result,
        "trace": trace,
        "effects": [],
        "read_only": True,
    }
    return validate_structured_execution_receipt_0_3(
        {**unsigned, "execution_sha256": canonical_hash(unsigned)}
    )
