"""Content-addressed limits for structured linked AILIG execution."""

from __future__ import annotations

from typing import Any

from ailig.validator import ValidationError, canonical_hash


LIMIT_MEMBERS = (
    "max_call_depth",
    "max_operations",
    "max_trace_entries",
    "max_argument_bytes",
    "max_live_value_bytes",
)


def validate_structured_linked_execution_limits_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", *LIMIT_MEMBERS, "read_only", "limits_sha256"
    }:
        raise ValidationError("$", "structured linked limits members differ")
    if (
        value["schema"] != "ailig.structured-linked-execution-limits/0.3"
        or value["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported structured linked limits")
    for member in LIMIT_MEMBERS:
        current = value[member]
        if (
            isinstance(current, bool)
            or not isinstance(current, int)
            or current < 0
            or current > 1_000_000_000
        ):
            raise ValidationError(f"$.{member}", "limit outside supported range")
    unsigned = {
        key: member for key, member in value.items()
        if key != "limits_sha256"
    }
    if value["limits_sha256"] != canonical_hash(unsigned):
        raise ValidationError(
            "$.limits_sha256", "structured linked limits identity mismatch"
        )
    return value


def build_structured_linked_execution_limits_0_3(
    max_call_depth: int,
    max_operations: int,
    max_trace_entries: int,
    max_argument_bytes: int,
    max_live_value_bytes: int,
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.structured-linked-execution-limits/0.3",
        "max_call_depth": max_call_depth,
        "max_operations": max_operations,
        "max_trace_entries": max_trace_entries,
        "max_argument_bytes": max_argument_bytes,
        "max_live_value_bytes": max_live_value_bytes,
        "read_only": True,
    }
    return validate_structured_linked_execution_limits_0_3(
        {**unsigned, "limits_sha256": canonical_hash(unsigned)}
    )
