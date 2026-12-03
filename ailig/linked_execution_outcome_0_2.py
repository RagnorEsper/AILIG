"""Typed, resource-bounded outcomes for linked AILIG execution."""

from __future__ import annotations

from typing import Any

from ailig.linked_executor_0_2 import (
    LinkedExecutionLimitError,
    execute_linked_module_0_2,
)
from ailig.linked_module_0_2 import validate_linked_module_0_2
from ailig.validator import ValidationError, canonical_hash


LIMIT_KEYS = {
    "schema",
    "max_call_depth",
    "max_operations",
    "max_trace_entries",
    "max_argument_bytes",
    "max_live_value_bytes",
    "read_only",
    "limits_sha256",
}


def validate_linked_execution_limits_0_2(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != LIMIT_KEYS:
        raise ValidationError("$", "invalid linked execution limit keys")
    if (
        value["schema"] != "ailig.linked-execution-limits/0.2"
        or value["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported linked execution limits")
    bounds = {
        "max_call_depth": (1, 1024),
        "max_operations": (1, 10_000_000),
        "max_trace_entries": (1, 10_000_000),
        "max_argument_bytes": (0, 1_000_000_000),
        "max_live_value_bytes": (1, 1_000_000_000),
    }
    for name, (minimum, maximum) in bounds.items():
        member = value[name]
        if (
            isinstance(member, bool)
            or not isinstance(member, int)
            or not minimum <= member <= maximum
        ):
            raise ValidationError(f"$.{name}", "limit is outside supported range")
    unsigned = {key: member for key, member in value.items() if key != "limits_sha256"}
    if value["limits_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.limits_sha256", "limit identity mismatch")
    return value


def build_linked_execution_limits_0_2(
    max_call_depth: int,
    max_operations: int,
    max_trace_entries: int,
    max_argument_bytes: int = 1_000_000_000,
    max_live_value_bytes: int = 1_000_000_000,
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.linked-execution-limits/0.2",
        "max_call_depth": max_call_depth,
        "max_operations": max_operations,
        "max_trace_entries": max_trace_entries,
        "max_argument_bytes": max_argument_bytes,
        "max_live_value_bytes": max_live_value_bytes,
        "read_only": True,
    }
    return validate_linked_execution_limits_0_2(
        {**unsigned, "limits_sha256": canonical_hash(unsigned)}
    )


def validate_linked_execution_outcome_0_2(value: Any) -> dict[str, Any]:
    expected = {
        "schema",
        "linked_sha256",
        "entrypoint",
        "arguments_sha256",
        "limits",
        "status",
        "receipt",
        "failure",
        "read_only",
        "outcome_sha256",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "invalid linked execution outcome keys")
    if (
        value["schema"] != "ailig.linked-execution-outcome/0.2"
        or value["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported linked execution outcome")
    validate_linked_execution_limits_0_2(value["limits"])
    if value["status"] == "succeeded":
        if not isinstance(value["receipt"], dict) or value["failure"] is not None:
            raise ValidationError("$.status", "successful outcome shape mismatch")
    elif value["status"] == "failed":
        failure = value["failure"]
        allowed = {
            ("validation", "invalid_arguments"),
            ("execution", "arithmetic_overflow"),
            ("resource", "call_depth_exceeded"),
            ("resource", "operation_budget_exceeded"),
            ("resource", "trace_budget_exceeded"),
            ("resource", "argument_bytes_exceeded"),
            ("resource", "live_value_bytes_exceeded"),
        }
        if (
            value["receipt"] is not None
            or not isinstance(failure, dict)
            or set(failure) != {"phase", "code"}
            or (failure["phase"], failure["code"]) not in allowed
        ):
            raise ValidationError("$.failure", "unsupported linked execution failure")
    else:
        raise ValidationError("$.status", "unknown outcome status")
    unsigned = {key: member for key, member in value.items() if key != "outcome_sha256"}
    if value["outcome_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.outcome_sha256", "outcome identity mismatch")
    return value


def execute_linked_module_outcome_0_2(
    linked: dict[str, Any],
    entrypoint: str,
    arguments: list[dict[str, Any]],
    limits: dict[str, Any],
) -> dict[str, Any]:
    validate_linked_module_0_2(linked)
    validate_linked_execution_limits_0_2(limits)
    failure = None
    receipt = None
    try:
        receipt = execute_linked_module_0_2(
            linked,
            entrypoint,
            arguments,
            limits={
                "max_call_depth": limits["max_call_depth"],
                "max_operations": limits["max_operations"],
                "max_trace_entries": limits["max_trace_entries"],
                "max_argument_bytes": limits["max_argument_bytes"],
                "max_live_value_bytes": limits["max_live_value_bytes"],
            },
        )
    except LinkedExecutionLimitError as error:
        failure = {"phase": "resource", "code": error.code}
    except OverflowError:
        failure = {"phase": "execution", "code": "arithmetic_overflow"}
    except (KeyError, TypeError, ValueError):
        failure = {"phase": "validation", "code": "invalid_arguments"}
    unsigned = {
        "schema": "ailig.linked-execution-outcome/0.2",
        "linked_sha256": linked["linked_sha256"],
        "entrypoint": entrypoint,
        "arguments_sha256": canonical_hash(arguments),
        "limits": limits,
        "status": "succeeded" if failure is None else "failed",
        "receipt": receipt,
        "failure": failure,
        "read_only": True,
    }
    return validate_linked_execution_outcome_0_2(
        {**unsigned, "outcome_sha256": canonical_hash(unsigned)}
    )
