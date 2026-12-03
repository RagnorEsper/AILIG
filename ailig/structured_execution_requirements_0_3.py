"""Exact static requirements for acyclic AILIG control flow 0.3."""
from __future__ import annotations

from typing import Any

from ailig.structured_control_flow_0_3 import (
    validate_structured_function_body_0_3,
)
from ailig.validator import ValidationError, canonical_hash


def validate_structured_execution_requirements_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "body_sha256", "max_operations", "max_trace_entries",
        "argument_bytes", "peak_live_value_bytes", "read_only",
        "requirements_sha256",
    }:
        raise ValidationError("$", "structured requirements members differ")
    if (
        value["schema"] != "ailig.structured-execution-requirements/0.3"
        or value["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported structured requirements")
    for member in (
        "max_operations",
        "max_trace_entries",
        "argument_bytes",
        "peak_live_value_bytes",
    ):
        current = value[member]
        if isinstance(current, bool) or not isinstance(current, int) or current < 0 or current > 2**64-1:
            raise ValidationError(f"$.{member}", "must be an unsigned u64 metric")
    if value["max_trace_entries"] < 1:
        raise ValidationError("$.max_trace_entries", "must include a terminator")
    unsigned = {
        key: member for key, member in value.items()
        if key != "requirements_sha256"
    }
    if value["requirements_sha256"] != canonical_hash(unsigned):
        raise ValidationError(
            "$.requirements_sha256", "structured requirements identity mismatch"
        )
    return value


def build_structured_execution_requirements_0_3(
    body: dict[str, Any],
) -> dict[str, Any]:
    body = validate_structured_function_body_0_3(body)
    from ailig.recursive_graph_0_4 import contains
    if contains(body["interface"]["types"]):
        raise ValidationError("$.body", "recursive graphs require linked executor")
    descriptors = {
        descriptor["type_sha256"]: descriptor["type"]
        for descriptor in body["interface"]["types"]
    }

    def width(identity: str) -> int:
        from ailig.structured_linked_executor_0_3 import semantic_runtime_width_0_3
        return semantic_runtime_width_0_3(descriptors[identity])

    blocks = {block["name"]: block for block in body["blocks"]}
    memo: dict[str, tuple[int, int, int]] = {}

    def derive(name: str) -> tuple[int, int, int]:
        if name in memo:
            return memo[name]
        block = blocks[name]
        local_operations = len(block["operations"])
        local_live = sum(
            width(parameter["type_sha256"])
            for parameter in block["parameters"]
        )
        local_peak = local_live
        for operation in block["operations"]:
            local_live += sum(
                width(output["type_sha256"])
                for output in operation["outputs"]
            )
            local_peak = max(local_peak, local_live)
        terminator = block["terminator"]
        if terminator["kind"] == "return":
            downstream = (0, 0, 0)
        elif terminator["kind"] == "jump":
            downstream = derive(terminator["target"])
        else:
            yes = derive(terminator["true_target"])
            no = derive(terminator["false_target"])
            downstream = tuple(max(left, right) for left, right in zip(yes, no))
        result = (
            local_operations + downstream[0],
            local_operations + 1 + downstream[1],
            max(local_peak, downstream[2]),
        )
        if any(component > 2**64-1 for component in result):
            raise ValidationError("$.requirements", "requirements exceed u64")
        memo[name] = result
        return result

    from ailig.call_graph_0_4 import blocks as block_order
    for block_name in block_order(body): derive(block_name)
    operations, trace, peak = memo[body["entry_block"]]
    entry = blocks[body["entry_block"]]
    arguments = sum(
        width(parameter["type_sha256"]) for parameter in entry["parameters"]
    )
    unsigned = {
        "schema": "ailig.structured-execution-requirements/0.3",
        "body_sha256": body["body_sha256"],
        "max_operations": operations,
        "max_trace_entries": trace,
        "argument_bytes": arguments,
        "peak_live_value_bytes": peak,
        "read_only": True,
    }
    return validate_structured_execution_requirements_0_3(
        {**unsigned, "requirements_sha256": canonical_hash(unsigned)}
    )
