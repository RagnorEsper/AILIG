"""Deterministic linked executor for structured AILIG CIR 0.3."""

from __future__ import annotations

from typing import Any
from ailig import float_bounded_0_4 as float_ext
from ailig import systems_integer_0_4 as int_ext
from ailig.indirect_call_0_4 import choose
from ailig import recursive_graph_0_4 as graph_ext

from ailig.char_semantics_0_3 import char_from_u32_0_3, char_to_u32_0_3, compare_char_0_3
from ailig.structured_linked_module_0_3 import (
    validate_structured_linked_module_0_3,
)
from ailig.structured_linked_execution_limits_0_3 import (
    build_structured_linked_execution_limits_0_3,
    validate_structured_linked_execution_limits_0_3,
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


def semantic_runtime_width_0_3(node: dict[str, Any]) -> int:
    result = _semantic_width(node)
    if not 0 <= result <= 2**64-1:
        raise ValidationError("$.type", "semantic width exceeds u64")
    return result


def _semantic_width(node: dict[str, Any]) -> int:
    """Return the exact maximum runtime width, in bytes, for a 0.3 value type."""
    if node.get("kind") in {"graph", "graph-ref"}:
        from ailig.recursive_graph_0_4 import width
        return width(node)
    name = node.get("name")
    if name == "bool":
        return 1
    if name in ("f32","f64"):return int(name[1:])//8
    if name == "char":
        return 4
    if name in INTEGER_BOUNDS:
        return int(name[1:]) // 8
    kind = node.get("kind")
    if kind == "array":
        return node["length"] * semantic_runtime_width_0_3(node["element"])
    if kind == "record":
        return sum(semantic_runtime_width_0_3(field["type"]) for field in node["fields"])
    if kind == "tuple":
        return sum(semantic_runtime_width_0_3(element) for element in node["elements"])
    if kind == "variant":
        return 1 + max(semantic_runtime_width_0_3(case["type"]) for case in node["cases"])
    if kind == "option":
        return 1 + semantic_runtime_width_0_3(node["value"])
    if kind == "result":
        return 1 + max(
            semantic_runtime_width_0_3(node["ok"]),
            semantic_runtime_width_0_3(node["error"]),
        )
    return bounded_width(node)


class StructuredLinkedExecutionLimitError(ValueError):
    """A stable resource exhaustion code."""


def validate_structured_linked_execution_receipt_0_3(
    value: Any,
    *,
    linked: dict[str, Any] | None = None,
) -> dict[str, Any]:
    expected = {
        "schema",
        "linked_sha256",
        "entrypoint",
        "arguments",
        "result",
        "trace",
        "effects",
        "read_only",
        "execution_sha256",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "structured linked receipt members differ")
    if (
        value["schema"] != "ailig.structured-linked-execution-receipt/0.3"
        or value["read_only"] is not True
        or value["effects"] != []
        or not isinstance(value["arguments"], list)
        or not isinstance(value["trace"], list)
        or not isinstance(value["result"], dict)
    ):
        raise ValidationError("$.schema", "invalid structured linked receipt")
    if linked is not None:
        validate_structured_linked_module_0_3(linked)
        if (
            value["linked_sha256"] != linked["linked_sha256"]
            or value["entrypoint"] not in linked["entrypoints"]
        ):
            raise ValidationError(
                "$.linked_sha256", "receipt differs from structured linked module"
            )
    unsigned = {
        key: member for key, member in value.items()
        if key != "execution_sha256"
    }
    if value["execution_sha256"] != canonical_hash(unsigned):
        raise ValidationError(
            "$.execution_sha256", "structured linked receipt identity mismatch"
        )
    return value


def execute_structured_linked_module_0_3(
    linked: dict[str, Any],
    entrypoint: str,
    arguments: list[dict[str, Any]],
    limits: dict[str, Any] | None = None,
    *,
    input_overrides: dict[
        tuple[str, str, str, str] | tuple[str, str, str, str, int], Any
    ] | None = None,
) -> dict[str, Any]:
    return _execute_structured_linked(linked,entrypoint,arguments,limits,input_overrides=input_overrides)


def _execute_structured_linked(linked,entrypoint,arguments,limits=None,*,input_overrides=None,memory_context=None):
    if memory_context is None:linked = validate_structured_linked_module_0_3(linked)
    else:
        from ailig.memory_cir_0_4 import validate
        from ailig.memory_operations_0_4 import OPERATIONS as MEMORY_OPERATIONS
        linked=validate(linked)
        if input_overrides:raise ValidationError('$.memory','memory execution does not admit input overrides')
    if entrypoint not in linked["entrypoints"]:
        raise ValidationError("$.entrypoint", "entrypoint is not exported")
    bodies = {body["function"]: body for body in linked["bodies"]}
    descriptors = {
        descriptor["type_sha256"]: descriptor["type"]
        for descriptor in linked["interface"]["types"]
    }
    limits = validate_structured_linked_execution_limits_0_3(
        limits
        if limits is not None
        else build_structured_linked_execution_limits_0_3(
            1_000_000_000,
            1_000_000_000,
            1_000_000_000,
            1_000_000_000,
            1_000_000_000,
        )
    )
    trace: list[dict[str, Any]] = []
    counters = {"operations": 0, "trace": 0, "live": 0}
    input_overrides = input_overrides or {}
    operation_occurrences: dict[tuple[str, str, str], int] = {}

    def scalar(identity: str, value: Any, path: str) -> Any:
        node=descriptors[identity]; name = node.get("name")
        if memory_context is not None:return memory_context.scalar(node,value)
        if node.get("kind") in graph_ext.KINDS:
            graph_ext.validate_value(value,node)
            return value
        if name == "bool":
            if not isinstance(value, bool):
                raise ValidationError(path, "expected bool")
        elif name in ("char","f32","f64"):
            validate_bounded_literal(value, node, path)
        elif name in INTEGER_BOUNDS:
            validate_bounded_literal(value, node, path)
        elif node.get("kind") in {"array", "record", "tuple", "variant", "option", "result"}:
            validate_typed_runtime_value_0_3(value, node, path)
        elif node.get("kind") in {"bytes","string"}:
            validate_bounded_literal(value,node,path)
        else: raise ValidationError(path, "linked executor does not support this value type")
        return value

    def width(identity: str) -> int:
        if memory_context is not None:return memory_context.width(descriptors[identity])
        return semantic_runtime_width_0_3(descriptors[identity])

    def check(counter: int, maximum: int, code: str) -> None:
        if counter > maximum:
            raise StructuredLinkedExecutionLimitError(code)

    def append_trace(item: dict[str, Any]) -> None:
        if memory_context is not None:memory_context.trace_event(item)
        trace.append(item)
        counters["trace"] += 1
        check(
            counters["trace"],
            limits["max_trace_entries"],
            "trace_budget_exceeded",
        )

    def run(
        function: str,
        call_arguments: list[dict[str, Any]],
        path: str,
        depth: int,
        ownership='borrow',
    ) -> dict[str, Any]:
        check(depth, limits["max_call_depth"], "call_depth_exceeded")
        body = bodies[function]
        blocks = {block["name"]: block for block in body["blocks"]}
        current = blocks[body["entry_block"]]
        if len(call_arguments) != len(current["parameters"]):
            raise ValidationError(path, "argument count mismatch")
        values: list[Any] = []
        for index, (argument, parameter) in enumerate(
            zip(call_arguments, current["parameters"], strict=True)
        ):
            if (
                not isinstance(argument, dict)
                or set(argument) != {"type_sha256", "value"}
                or argument["type_sha256"] != parameter["type_sha256"]
            ):
                raise ValidationError(
                    f"{path}[{index}]", "argument type mismatch"
                )
            values.append(
                scalar(
                    argument["type_sha256"],
                    argument["value"],
                    f"{path}[{index}].value",
                )
            )
        frame_live = sum(
            width(parameter["type_sha256"])
            for parameter in current["parameters"]
        )
        counters["live"] += frame_live
        check(
            counters["live"],
            limits["max_live_value_bytes"],
            "live_value_bytes_exceeded",
        )
        if memory_context is not None:
            checked_arguments=[{'type_sha256':a['type_sha256'],'value':v} for a,v in zip(call_arguments,values,strict=True)]
            bound_arguments=memory_context.begin_call(checked_arguments,ownership)
            values=[argument['value'] for argument in bound_arguments]
        while True:
            available = {
                f"param:{parameter['name']}": value
                for parameter, value in zip(
                    current["parameters"], values, strict=True
                )
            }
            for operation in current["operations"]:
                operation_key = (
                    function, current["name"], operation["id"]
                )
                occurrence = operation_occurrences.get(operation_key, 0)
                operation_occurrences[operation_key] = occurrence + 1
                counters["operations"] += 1
                check(
                    counters["operations"],
                    limits["max_operations"],
                    "operation_budget_exceeded",
                )
                resolved = []
                for port in operation["inputs"]:
                    port_key = (*operation_key, port["name"])
                    override = input_overrides.get(
                        (*port_key, occurrence),
                        input_overrides.get(port_key),
                    )
                    resolved.append(
                        override
                        if override is not None
                        else (
                            available[port["source"]]
                            if "source" in port
                            else port["literal"]
                        )
                    )
                opcode = operation["op"]
                if memory_context is not None:
                    resolved=[memory_context.literal(descriptors[port['type_sha256']],value) if 'literal' in port else value for port,value in zip(operation['inputs'],resolved,strict=True)]
                    resolved=[scalar(port['type_sha256'],value,path) for port,value in zip(operation['inputs'],resolved,strict=True)]
                named={port["name"]:resolved[index] for index,port in enumerate(operation["inputs"])}
                if opcode in {"call.pure","call.table","call.memory"}:
                    callee = choose(operation,named["selector"]) if opcode=="call.table" else operation['callee']
                    callee_body = bodies[callee]
                    callee_blocks = {
                        block["name"]: block
                        for block in callee_body["blocks"]
                    }
                    callee_parameters = callee_blocks[
                        callee_body["entry_block"]
                    ]["parameters"]
                    nested = [
                        {
                            "type_sha256": parameter["type_sha256"],
                            "value": resolved[index],
                        }
                        for index, parameter in enumerate(
                            callee_parameters
                        )
                    ]
                    produced = run(
                        callee,
                        nested,
                        f"{path}.{function}.{current['name']}.{operation['id']}",
                        depth + 1,
                        operation.get('ownership','borrow'),
                    )["value"]
                elif memory_context is not None and opcode in MEMORY_OPERATIONS:
                    produced=memory_context.operation(operation,named)
                elif opcode in graph_ext.OPERATIONS:
                    graph_type = descriptors[operation["outputs"][0]["type_sha256"]] if opcode == "graph.empty" else descriptors[operation["inputs"][0]["type_sha256"]]
                    produced = graph_ext.execute(opcode, named, graph_type)
                elif opcode in {"const.int", "const.bool"}:
                    produced = resolved[0]
                elif opcode in {"const.bytes", "const.string", "const.char"} or opcode in INTEGER_CONSTANT_OPCODES | float_ext.CONSTANTS: produced=resolved[0]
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
                elif opcode in int_ext.OPERATIONS:produced=int_ext.execute(opcode,named)
                elif opcode in float_ext.OPERATIONS: produced=float_ext.execute(opcode,named)
                elif opcode in CHAR_COMPARISON_OPCODES: produced=compare_char_0_3(opcode,named["left"],named["right"],path)
                elif opcode == "char.to-u32": produced=char_to_u32_0_3(named["value"],path)
                elif opcode == "char.from-u32": produced=char_from_u32_0_3(named["value"],path)
                elif opcode in INTEGER_ARITHMETIC_OPCODES | INTEGER_COMPARISON_OPCODES:
                    produced = execute_integer_binary_0_3(
                        opcode,
                        named["left"],
                        named["right"],
                        path,
                    )
                elif opcode=="bool.not": produced=not named["value"]
                elif opcode=="bool.and": produced=named["left"] and named["right"]
                elif opcode=="bool.or": produced=named["left"] or named["right"]
                elif opcode == "array.make":
                    produced = resolved
                elif opcode == "array.get":
                    produced = named["value"][operation["selector"]]
                elif opcode == "record.make":
                    produced = {
                        port["name"]: resolved[index]
                        for index, port in enumerate(operation["inputs"])
                    }
                elif opcode == "record.get":
                    produced = named["value"][operation["selector"]]
                elif opcode == "tuple.make":
                    produced = list(resolved)
                elif opcode == "tuple.get":
                    produced = named["value"][operation["selector"]]
                elif opcode == "variant.make":
                    produced = {"case": operation["selector"], "value": named["payload"]}
                elif opcode == "variant.is-case":
                    produced = named["value"]["case"] == operation["selector"]
                elif opcode == "variant.case-value":
                    selected = operation["selector"]
                    if named["value"]["case"] != selected:
                        raise ValidationError(path, f"Variant case is not {selected}")
                    produced = named["value"]["value"]
                elif opcode == "option.none":
                    produced = {"case": "none"}
                elif opcode == "option.some":
                    produced = {"case": "some", "value": named["payload"]}
                elif opcode == "option.is-some":
                    produced = named["value"]["case"] == "some"
                elif opcode == "option.some-value":
                    if named["value"]["case"] != "some":
                        raise ValidationError(path, "Option case is not some")
                    produced = named["value"]["value"]
                elif opcode=="result.ok": produced={"case":"ok","value":named["payload"]}
                elif opcode=="result.error": produced={"case":"error","value":named["payload"]}
                elif opcode=="result.is-ok": produced=named["value"]["case"]=="ok"
                elif opcode in {"result.ok-value","result.error-value"}:
                    expected="ok" if opcode=="result.ok-value" else "error"
                    if named["value"]["case"] != expected: raise ValidationError(path,f"Result case is not {expected}")
                    produced=named["value"]["value"]
                else: raise ValidationError(path,f"unsupported structured opcode {opcode}")
                output = operation["outputs"][0]
                produced = scalar(
                    output["type_sha256"],
                    produced,
                    f"{path}.{function}.{current['name']}.{operation['id']}",
                )
                available[f"{operation['id']}:{output['name']}"] = produced
                output_bytes = width(output["type_sha256"])
                frame_live += output_bytes
                counters["live"] += output_bytes
                check(
                    counters["live"],
                    limits["max_live_value_bytes"],
                    "live_value_bytes_exceeded",
                )
                append_trace(
                    {
                        "function": function,
                        "block": current["name"],
                        "operation": operation["id"],
                        "occurrence": occurrence,
                        "op": opcode,
                        "output": output["name"],
                        "type_sha256": output["type_sha256"],
                        "value": produced,
                    }
                )
            terminator = current["terminator"]
            kind = terminator["kind"]
            if kind == "return":
                returned = terminator["value"]
                append_trace(
                    {
                        "function": function,
                        "block": current["name"],
                        "terminator": "return",
                        "target": None,
                    }
                )
                result = {
                    "type_sha256": returned["type_sha256"],
                    "value": available[returned["source"]],
                }
                counters["live"] -= frame_live
                if memory_context is not None:memory_context.end_call(result)
                return result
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
            append_trace(
                {
                    "function": function,
                    "block": current["name"],
                    "terminator": kind,
                    "target": target,
                }
            )
            values = [available[argument["source"]] for argument in edge]
            if memory_context is not None:
                for argument,value in zip(edge,values,strict=True):scalar(argument['type_sha256'],value,path)
            current = blocks[target]
            counters["live"] -= frame_live
            frame_live = sum(
                width(parameter["type_sha256"])
                for parameter in current["parameters"]
            )
            counters["live"] += frame_live
            check(
                counters["live"],
                limits["max_live_value_bytes"],
                "live_value_bytes_exceeded",
            )

    canonical_arguments = [dict(argument) for argument in arguments]
    entry_body = bodies[entrypoint]
    entry_blocks = {
        block["name"]: block for block in entry_body["blocks"]
    }
    argument_bytes = sum(
        width(parameter["type_sha256"])
        for parameter in entry_blocks[entry_body["entry_block"]]["parameters"]
    )
    check(
        argument_bytes,
        limits["max_argument_bytes"],
        "argument_bytes_exceeded",
    )
    result = run(entrypoint, canonical_arguments, "$.arguments", 1)
    if memory_context is not None:return memory_context.finish(canonical_arguments,result,trace)
    unsigned = {
        "schema": "ailig.structured-linked-execution-receipt/0.3",
        "linked_sha256": linked["linked_sha256"],
        "entrypoint": entrypoint,
        "arguments": canonical_arguments,
        "result": result,
        "trace": trace,
        "effects": [],
        "read_only": True,
    }
    return validate_structured_linked_execution_receipt_0_3(
        {**unsigned, "execution_sha256": canonical_hash(unsigned)},
        linked=linked,
    )
