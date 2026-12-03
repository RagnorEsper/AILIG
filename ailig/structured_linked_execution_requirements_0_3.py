"""Exact requirements for acyclic structured linked AILIG modules."""

from __future__ import annotations

from typing import Any
from ailig.call_graph_0_4 import blocks as block_order, functions as function_order

from ailig.structured_linked_module_0_3 import (
    validate_structured_linked_module_0_3,
)
from ailig.validator import ValidationError, canonical_hash


def validate_structured_linked_execution_requirements_0_3(
    value: Any,
) -> dict[str, Any]:
    expected = {
        "schema",
        "linked_sha256",
        "entrypoints",
        "read_only",
        "requirements_sha256",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "structured linked requirements members differ")
    if (
        value["schema"]
        != "ailig.structured-linked-execution-requirements/0.3"
        or value["read_only"] is not True
        or not isinstance(value["entrypoints"], list)
        or not value["entrypoints"]
    ):
        raise ValidationError(
            "$.schema", "unsupported structured linked requirements"
        )
    names: list[str] = []
    fields = (
        "call_depth",
        "max_operations",
        "max_trace_entries",
        "argument_bytes",
        "peak_live_value_bytes",
    )
    for index, requirement in enumerate(value["entrypoints"]):
        if not isinstance(requirement, dict) or set(requirement) != {
            "name",
            *fields,
        }:
            raise ValidationError(
                f"$.entrypoints[{index}]", "invalid entrypoint requirement"
            )
        names.append(requirement["name"])
        for field in fields:
            member = requirement[field]
            minimum = (
                1
                if field in {"call_depth", "max_trace_entries"}
                else 0
            )
            if (
                isinstance(member, bool)
                or not isinstance(member, int)
                or member < minimum or member > 2**64-1
            ):
                raise ValidationError(
                    f"$.entrypoints[{index}].{field}",
                    "requirement is outside its range",
                )
        if requirement["max_trace_entries"] <= requirement["max_operations"]:
            raise ValidationError(
                f"$.entrypoints[{index}]",
                "structured trace must include at least one terminator",
            )
    if names != sorted(set(names)):
        raise ValidationError("$.entrypoints", "entrypoints must be unique and sorted")
    unsigned = {
        key: member for key, member in value.items()
        if key != "requirements_sha256"
    }
    if value["requirements_sha256"] != canonical_hash(unsigned):
        raise ValidationError(
            "$.requirements_sha256",
            "structured linked requirements identity mismatch",
        )
    return value


def build_structured_linked_execution_requirements_0_3(
    linked: dict[str, Any],
) -> dict[str, Any]:
    linked = validate_structured_linked_module_0_3(linked)
    bodies = {body["function"]: body for body in linked["bodies"]}
    descriptors = {
        descriptor["type_sha256"]: descriptor["type"]
        for descriptor in linked["interface"]["types"]
    }

    def width(identity: str) -> int:
        from ailig.structured_linked_executor_0_3 import semantic_runtime_width_0_3
        return semantic_runtime_width_0_3(descriptors[identity])

    # depth, operations, trace, argument bytes, peak live bytes
    function_memo: dict[str, tuple[int, int, int, int, int]] = {}

    def function_cost(function: str) -> tuple[int, int, int, int, int]:
        if function in function_memo:
            return function_memo[function]
        body = bodies[function]
        blocks = {block["name"]: block for block in body["blocks"]}
        block_memo: dict[str, tuple[int, int, int, int]] = {}

        # depth, operations, trace, peak live bytes from this block to return
        def block_cost(name: str) -> tuple[int, int, int, int]:
            if name in block_memo:
                return block_memo[name]
            block = blocks[name]
            depth = 1
            operations = 0
            trace = 0
            live = sum(
                width(parameter["type_sha256"])
                for parameter in block["parameters"]
            )
            peak = live
            for operation in block["operations"]:
                operations += 1
                trace += 1
                if operation["op"] == "call.table":
                    choices=[function_cost(callee) for callee in operation["callees"]]
                    child=tuple(max(row[i] for row in choices) for i in range(5))
                    depth=max(depth,1+child[0]);operations+=child[1];trace+=child[2];peak=max(peak,live+child[4])
                if operation["op"] == "call.pure":
                    (
                        child_depth,
                        child_operations,
                        child_trace,
                        _,
                        child_peak,
                    ) = function_cost(operation["callee"])
                    depth = max(depth, 1 + child_depth)
                    operations += child_operations
                    trace += child_trace
                    peak = max(peak, live + child_peak)
                for output in operation["outputs"]:
                    live += width(output["type_sha256"])
                    peak = max(peak, live)
            terminator = block["terminator"]
            if terminator["kind"] == "return":
                downstream = (1, 0, 0, 0)
            elif terminator["kind"] == "jump":
                downstream = block_cost(terminator["target"])
            else:
                yes = block_cost(terminator["true_target"])
                no = block_cost(terminator["false_target"])
                downstream = tuple(
                    max(left, right) for left, right in zip(yes, no)
                )
            result = (
                max(depth, downstream[0]),
                operations + downstream[1],
                trace + 1 + downstream[2],
                max(peak, downstream[3]),
            )
            if any(component > 2**64-1 for component in result):
                raise ValidationError("$.requirements", "requirements exceed u64")
            block_memo[name] = result
            return result

        for block_name in block_order(body): block_cost(block_name)
        depth, operations, trace, peak = block_memo[body["entry_block"]]
        entry = blocks[body["entry_block"]]
        argument_bytes = sum(
            width(parameter["type_sha256"])
            for parameter in entry["parameters"]
        )
        function_memo[function] = (
            depth,
            operations,
            trace,
            argument_bytes,
            peak,
        )
        return function_memo[function]

    for function_name in function_order(bodies, linked["entrypoints"]): function_cost(function_name)
    entrypoints = []
    for name in linked["entrypoints"]:
        depth, operations, trace, argument_bytes, peak = function_cost(name)
        entrypoints.append(
            {
                "name": name,
                "call_depth": depth,
                "max_operations": operations,
                "max_trace_entries": trace,
                "argument_bytes": argument_bytes,
                "peak_live_value_bytes": peak,
            }
        )
    unsigned = {
        "schema": "ailig.structured-linked-execution-requirements/0.3",
        "linked_sha256": linked["linked_sha256"],
        "entrypoints": entrypoints,
        "read_only": True,
    }
    return validate_structured_linked_execution_requirements_0_3(
        {**unsigned, "requirements_sha256": canonical_hash(unsigned)}
    )
