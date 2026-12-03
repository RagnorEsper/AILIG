"""Deterministic multi-function executor for linked AILIG CIR 0.2."""

from __future__ import annotations

from typing import Any

from ailig.linked_module_0_2 import validate_linked_module_0_2
from ailig.validator import ValidationError, canonical_hash


class LinkedExecutionLimitError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _bounds(name: str) -> tuple[int, int]:
    bits = int(name[1:])
    signed = name.startswith("i")
    low = -(2 ** (bits - 1)) if signed else 0
    high = 2 ** (bits - int(signed)) - 1
    return max(low, -(2**63)), min(high, 2**64 - 1)


def validate_linked_execution_receipt_0_2(
    value: Any, *, linked: dict[str, Any] | None = None
) -> dict[str, Any]:
    expected = {
        "schema",
        "linked_sha256",
        "entrypoint",
        "arguments",
        "status",
        "result",
        "trace",
        "effects",
        "read_only",
        "execution_sha256",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "invalid linked execution receipt keys")
    if (
        value["schema"] != "ailig.linked-execution-receipt/0.2"
        or value["status"] != "succeeded"
        or value["effects"] != []
        or value["read_only"] is not True
        or not isinstance(value["trace"], list)
        or not value["trace"]
    ):
        raise ValidationError("$.schema", "invalid linked execution receipt")
    if linked is not None:
        validate_linked_module_0_2(linked)
        if (
            value["linked_sha256"] != linked["linked_sha256"]
            or value["entrypoint"] not in linked["entrypoints"]
        ):
            raise ValidationError(
                "$.linked_sha256", "receipt differs from linked module"
            )
    unsigned = {key: item for key, item in value.items() if key != "execution_sha256"}
    if value["execution_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.execution_sha256", "execution identity mismatch")
    return value


def execute_linked_module_0_2(
    linked: dict[str, Any],
    entrypoint: str,
    arguments: list[dict[str, Any]],
    limits: dict[str, int] | None = None,
) -> dict[str, Any]:
    validate_linked_module_0_2(linked)
    if entrypoint not in linked["entrypoints"]:
        raise ValueError("entrypoint is not exported by linked module")
    bodies = {body["function"]: body for body in linked["bodies"]}
    descriptors = {
        descriptor["type_sha256"]: descriptor["type"]
        for descriptor in linked["interface"]["types"]
    }
    trace: list[str] = []
    effective_limits = limits or {
        "max_call_depth": 1024,
        "max_operations": 10_000_000,
        "max_trace_entries": 10_000_000,
        "max_argument_bytes": 1_000_000_000,
        "max_live_value_bytes": 1_000_000_000,
    }
    counters = {"operations": 0, "live_value_bytes": 0}

    def width(identity: str) -> int:
        return {"bool": 1, "i32": 4, "i64": 8}[
            descriptors[identity]["name"]
        ]

    def run(
        function: str, call_arguments: list[dict[str, Any]], depth: int
    ) -> dict[str, Any]:
        if depth > effective_limits["max_call_depth"]:
            raise LinkedExecutionLimitError("call_depth_exceeded")
        body = bodies[function]
        if len(call_arguments) != len(body["parameters"]):
            raise ValueError(f"{function}: argument count mismatch")
        available: dict[str, Any] = {}
        canonical_arguments: list[dict[str, Any]] = []
        frame_live_bytes = 0
        for argument, parameter in zip(
            call_arguments, body["parameters"], strict=True
        ):
            if (
                set(argument) != {"name", "type_sha256", "value"}
                or argument["name"] != parameter["name"]
                or argument["type_sha256"] != parameter["type_sha256"]
            ):
                raise ValueError(f"{function}: argument differs from parameter")
            node = descriptors[argument["type_sha256"]]
            value = argument["value"]
            if node["name"] == "bool":
                if not isinstance(value, bool):
                    raise ValueError(f"{function}: bool argument required")
            else:
                if isinstance(value, bool) or not isinstance(value, int):
                    raise ValueError(f"{function}: integer argument required")
                low, high = _bounds(node["name"])
                if not low <= value <= high:
                    raise ValueError(f"{function}: argument outside declared width")
            available[f"param:{parameter['name']}"] = value
            canonical_arguments.append(dict(argument))
            frame_live_bytes += width(parameter["type_sha256"])
        if (
            depth == 1
            and frame_live_bytes > effective_limits["max_argument_bytes"]
        ):
            raise LinkedExecutionLimitError("argument_bytes_exceeded")
        counters["live_value_bytes"] += frame_live_bytes
        if (
            counters["live_value_bytes"]
            > effective_limits["max_live_value_bytes"]
        ):
            raise LinkedExecutionLimitError("live_value_bytes_exceeded")
        result = None
        for operation in body["operations"]:
            counters["operations"] += 1
            if counters["operations"] > effective_limits["max_operations"]:
                raise LinkedExecutionLimitError("operation_budget_exceeded")
            if len(trace) >= effective_limits["max_trace_entries"]:
                raise LinkedExecutionLimitError("trace_budget_exceeded")
            trace.append(f"{function}.{operation['id']}")
            inputs = {
                port["name"]: (
                    port["literal"]
                    if "literal" in port
                    else available[port["source"]]
                )
                for port in operation["inputs"]
            }
            opcode = operation["op"]
            if opcode == "result.return":
                result = {
                    "type_sha256": operation["inputs"][0]["type_sha256"],
                    "value": inputs["value"],
                }
                continue
            if opcode == "call.pure":
                callee_body = bodies[operation["callee"]]
                nested_arguments = [
                    {
                        "name": parameter["name"],
                        "type_sha256": parameter["type_sha256"],
                        "value": inputs[parameter["name"]],
                    }
                    for parameter in callee_body["parameters"]
                ]
                value = run(operation["callee"], nested_arguments, depth + 1)["value"]
            elif opcode in {"const.int", "const.bool"}:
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
            else:
                value = (
                    inputs["if_true"]
                    if inputs["condition"]
                    else inputs["if_false"]
                )
            output = operation["outputs"][0]
            node = descriptors[output["type_sha256"]]
            if node["name"] != "bool":
                low, high = _bounds(node["name"])
                if isinstance(value, bool) or not low <= value <= high:
                    raise OverflowError(
                        f"{function}.{operation['id']}: checked integer overflow"
                    )
            available[f"{operation['id']}:value"] = value
            output_bytes = width(output["type_sha256"])
            frame_live_bytes += output_bytes
            counters["live_value_bytes"] += output_bytes
            if (
                counters["live_value_bytes"]
                > effective_limits["max_live_value_bytes"]
            ):
                raise LinkedExecutionLimitError("live_value_bytes_exceeded")
        if result is None:
            raise ValueError(f"{function}: body did not return")
        counters["live_value_bytes"] -= frame_live_bytes
        return result

    result = run(entrypoint, arguments, 1)
    unsigned = {
        "schema": "ailig.linked-execution-receipt/0.2",
        "linked_sha256": linked["linked_sha256"],
        "entrypoint": entrypoint,
        "arguments": [dict(argument) for argument in arguments],
        "status": "succeeded",
        "result": result,
        "trace": trace,
        "effects": [],
        "read_only": True,
    }
    return validate_linked_execution_receipt_0_2(
        {**unsigned, "execution_sha256": canonical_hash(unsigned)},
        linked=linked,
    )
