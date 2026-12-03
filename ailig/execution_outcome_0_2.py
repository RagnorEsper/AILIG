"""Canonical success/failure envelope for typed CIR 0.2 execution."""

from __future__ import annotations

from typing import Any

from ailig.cir_executor_0_2 import execute_typed_function_body
from ailig.validator import (
    ValidationError,
    canonical_hash,
    validate_typed_execution_receipt,
    validate_typed_function_body,
)


def _finish(unsigned: dict[str, Any]) -> dict[str, Any]:
    return {**unsigned, "outcome_sha256": canonical_hash(unsigned)}


def execute_typed_function_body_outcome(
    body: dict[str, Any], arguments: list[dict[str, Any]]
) -> dict[str, Any]:
    subject_sha256 = canonical_hash(body)
    arguments_sha256 = canonical_hash(arguments)
    try:
        validate_typed_function_body(body)
    except ValidationError:
        return _finish(
            {
                "schema": "ailig.typed-execution-outcome/0.2",
                "subject_sha256": subject_sha256,
                "arguments_sha256": arguments_sha256,
                "status": "failed",
                "receipt": None,
                "failure": {
                    "phase": "validation",
                    "code": "invalid_body",
                    "operation": None,
                },
                "effects": [],
                "read_only": True,
            }
        )
    try:
        receipt = execute_typed_function_body(body, arguments)
    except OverflowError as error:
        operation = str(error).split(":", 1)[0] or None
        failure = {
            "phase": "execution",
            "code": "arithmetic_overflow",
            "operation": operation,
        }
    except (KeyError, TypeError, ValueError):
        failure = {
            "phase": "argument",
            "code": "invalid_arguments",
            "operation": None,
        }
    else:
        return _finish(
            {
                "schema": "ailig.typed-execution-outcome/0.2",
                "subject_sha256": subject_sha256,
                "arguments_sha256": arguments_sha256,
                "status": "succeeded",
                "receipt": receipt,
                "failure": None,
                "effects": [],
                "read_only": True,
            }
        )
    return _finish(
        {
            "schema": "ailig.typed-execution-outcome/0.2",
            "subject_sha256": subject_sha256,
            "arguments_sha256": arguments_sha256,
            "status": "failed",
            "receipt": None,
            "failure": failure,
            "effects": [],
            "read_only": True,
        }
    )


def validate_typed_execution_outcome(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "subject_sha256",
        "arguments_sha256",
        "status",
        "receipt",
        "failure",
        "effects",
        "read_only",
        "outcome_sha256",
    }:
        raise ValidationError("$", "invalid typed execution outcome members")
    if (
        value["schema"] != "ailig.typed-execution-outcome/0.2"
        or value["read_only"] is not True
        or value["effects"] != []
        or value["status"] not in {"succeeded", "failed"}
    ):
        raise ValidationError("$", "invalid typed execution outcome contract")
    if value["status"] == "succeeded":
        if value["failure"] is not None or not isinstance(value["receipt"], dict):
            raise ValidationError("$", "success outcome must contain only a receipt")
        validate_typed_execution_receipt(value["receipt"])
    else:
        failure = value["failure"]
        if value["receipt"] is not None or not isinstance(failure, dict) or set(failure) != {
            "phase",
            "code",
            "operation",
        }:
            raise ValidationError("$", "failure outcome must contain only failure evidence")
        if (failure["phase"], failure["code"]) not in {
            ("validation", "invalid_body"),
            ("argument", "invalid_arguments"),
            ("execution", "arithmetic_overflow"),
        }:
            raise ValidationError("$.failure", "unknown typed execution failure")
        if failure["operation"] is not None and (
            not isinstance(failure["operation"], str) or not failure["operation"]
        ):
            raise ValidationError("$.failure.operation", "invalid operation identity")
    unsigned = dict(value)
    declared = unsigned.pop("outcome_sha256")
    if declared != canonical_hash(unsigned):
        raise ValidationError("$.outcome_sha256", "typed execution outcome identity mismatch")
    return value
