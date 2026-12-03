"""Typed outcomes for bounded structured AILIG 0.3 execution."""
from __future__ import annotations

from typing import Any

from ailig.structured_control_flow_0_3 import (
    validate_structured_function_body_0_3,
)
from ailig.structured_execution_limits_0_3 import (
    validate_structured_execution_limits_0_3,
)
from ailig.structured_executor_0_3 import (
    StructuredExecutionLimitError,
    execute_structured_function_body_0_3,
    validate_structured_execution_receipt_0_3,
)
from ailig.validator import ValidationError, canonical_hash


ALLOWED_FAILURES = {
    ("validation", "invalid_body"),
    ("argument", "invalid_arguments"),
    ("execution", "arithmetic_overflow"),
    ("resource", "operation_budget_exceeded"),
    ("resource", "trace_budget_exceeded"),
    ("resource", "argument_bytes_exceeded"),
    ("resource", "live_value_bytes_exceeded"),
}


def validate_structured_execution_outcome_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "body_sha256", "arguments_sha256", "limits", "status",
        "receipt", "failure", "effects", "read_only", "outcome_sha256",
    }:
        raise ValidationError("$", "structured outcome members differ")
    if (
        value["schema"] != "ailig.structured-execution-outcome/0.3"
        or value["read_only"] is not True
        or value["effects"] != []
        or value["status"] not in {"succeeded", "failed"}
    ):
        raise ValidationError("$.schema", "unsupported structured outcome")
    validate_structured_execution_limits_0_3(value["limits"])
    if value["status"] == "succeeded":
        if value["failure"] is not None:
            raise ValidationError("$.failure", "success cannot contain failure")
        receipt = validate_structured_execution_receipt_0_3(value["receipt"])
        if receipt["body_sha256"] != value["body_sha256"]:
            raise ValidationError("$.receipt", "receipt body binding mismatch")
    else:
        failure = value["failure"]
        if (
            value["receipt"] is not None
            or not isinstance(failure, dict)
            or set(failure) != {"phase", "code"}
            or (failure["phase"], failure["code"]) not in ALLOWED_FAILURES
        ):
            raise ValidationError("$.failure", "unsupported structured failure")
    unsigned = {
        key: member for key, member in value.items()
        if key != "outcome_sha256"
    }
    if value["outcome_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.outcome_sha256", "structured outcome identity mismatch")
    return value


def execute_structured_function_body_outcome_0_3(
    body: dict[str, Any],
    arguments: list[dict[str, Any]],
    limits: dict[str, Any],
) -> dict[str, Any]:
    body_sha256 = canonical_hash(body)
    arguments_sha256 = canonical_hash(arguments)
    validate_structured_execution_limits_0_3(limits)
    failure = None
    receipt = None
    try:
        validate_structured_function_body_0_3(body)
    except ValidationError:
        failure = {"phase": "validation", "code": "invalid_body"}
    else:
        body_sha256 = body["body_sha256"]
        try:
            receipt = execute_structured_function_body_0_3(
                body, arguments, limits
            )
        except StructuredExecutionLimitError as error:
            failure = {"phase": "resource", "code": str(error)}
        except ValidationError as error:
            failure = {
                "phase": (
                    "execution"
                    if error.path.startswith("$.blocks.")
                    else "argument"
                ),
                "code": (
                    "arithmetic_overflow"
                    if error.path.startswith("$.blocks.")
                    else "invalid_arguments"
                ),
            }
        except (KeyError, TypeError, ValueError):
            failure = {"phase": "argument", "code": "invalid_arguments"}
    unsigned = {
        "schema": "ailig.structured-execution-outcome/0.3",
        "body_sha256": body_sha256,
        "arguments_sha256": arguments_sha256,
        "limits": limits,
        "status": "succeeded" if failure is None else "failed",
        "receipt": receipt,
        "failure": failure,
        "effects": [],
        "read_only": True,
    }
    return validate_structured_execution_outcome_0_3(
        {**unsigned, "outcome_sha256": canonical_hash(unsigned)}
    )
