"""Exact static resource requirements for acyclic pure linked modules."""

from __future__ import annotations

from typing import Any

from ailig.linked_module_0_2 import validate_linked_module_0_2
from ailig.validator import ValidationError, canonical_hash


def validate_linked_execution_requirements_0_2(value: Any) -> dict[str, Any]:
    expected = {
        "schema",
        "linked_sha256",
        "entrypoints",
        "read_only",
        "requirements_sha256",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "invalid linked execution requirement keys")
    if (
        value["schema"] != "ailig.linked-execution-requirements/0.2"
        or value["read_only"] is not True
        or not isinstance(value["entrypoints"], list)
        or not value["entrypoints"]
    ):
        raise ValidationError("$.schema", "unsupported linked execution requirements")
    names = []
    for index, requirement in enumerate(value["entrypoints"]):
        if not isinstance(requirement, dict) or set(requirement) != {
            "name",
            "call_depth",
            "operations",
            "trace_entries",
            "argument_bytes",
            "peak_live_value_bytes",
        }:
            raise ValidationError(
                f"$.entrypoints[{index}]", "invalid entrypoint requirement"
            )
        names.append(requirement["name"])
        for field in (
            "call_depth",
            "operations",
            "trace_entries",
            "argument_bytes",
            "peak_live_value_bytes",
        ):
            member = requirement[field]
            minimum = 0 if field == "argument_bytes" else 1
            if (
                isinstance(member, bool)
                or not isinstance(member, int)
                or member < minimum
            ):
                raise ValidationError(
                    f"$.entrypoints[{index}].{field}", "requirement must be positive"
                )
        if requirement["operations"] != requirement["trace_entries"]:
            raise ValidationError(
                f"$.entrypoints[{index}]",
                "linear pure core has one trace entry per operation",
            )
    if names != sorted(set(names)):
        raise ValidationError("$.entrypoints", "entrypoints must be unique and sorted")
    unsigned = {
        key: member for key, member in value.items() if key != "requirements_sha256"
    }
    if value["requirements_sha256"] != canonical_hash(unsigned):
        raise ValidationError(
            "$.requirements_sha256", "requirement identity mismatch"
        )
    return value


def build_linked_execution_requirements_0_2(
    linked: dict[str, Any],
) -> dict[str, Any]:
    validate_linked_module_0_2(linked)
    bodies = {body["function"]: body for body in linked["bodies"]}
    descriptors = {
        descriptor["type_sha256"]: descriptor["type"]
        for descriptor in linked["interface"]["types"]
    }
    widths = {"bool": 1, "i32": 4, "i64": 8}

    def width(identity: str) -> int:
        node = descriptors[identity]
        if node["kind"] != "primitive" or node["name"] not in widths:
            raise ValueError("linked pure core requires a sized primitive")
        return widths[node["name"]]

    memo: dict[str, tuple[int, int, int, int]] = {}

    def cost(name: str) -> tuple[int, int, int, int]:
        if name in memo:
            return memo[name]
        operations = len(bodies[name]["operations"])
        depth = 1
        argument_bytes = sum(
            width(parameter["type_sha256"])
            for parameter in bodies[name]["parameters"]
        )
        live = argument_bytes
        peak = live
        for operation in bodies[name]["operations"]:
            if operation["op"] == "call.pure":
                child_depth, child_operations, _, child_peak = cost(
                    operation["callee"]
                )
                depth = max(depth, 1 + child_depth)
                operations += child_operations
                peak = max(peak, live + child_peak)
            if operation["outputs"]:
                live += width(operation["outputs"][0]["type_sha256"])
                peak = max(peak, live)
        memo[name] = (depth, operations, argument_bytes, peak)
        return memo[name]

    entrypoints = []
    for name in linked["entrypoints"]:
        depth, operations, argument_bytes, peak = cost(name)
        entrypoints.append(
            {
                "name": name,
                "call_depth": depth,
                "operations": operations,
                "trace_entries": operations,
                "argument_bytes": argument_bytes,
                "peak_live_value_bytes": peak,
            }
        )
    unsigned = {
        "schema": "ailig.linked-execution-requirements/0.2",
        "linked_sha256": linked["linked_sha256"],
        "entrypoints": entrypoints,
        "read_only": True,
    }
    return validate_linked_execution_requirements_0_2(
        {**unsigned, "requirements_sha256": canonical_hash(unsigned)}
    )
