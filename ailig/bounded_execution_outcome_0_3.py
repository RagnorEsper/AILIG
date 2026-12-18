"""Total structured outcomes for bounded AILIG CIR 0.3 execution."""
from __future__ import annotations

from typing import Any

from ailig.memory_json_0_4 import equal
from ailig.bounded_executor_0_3 import execute_typed_function_body_0_3
from ailig.typed_function_body_0_3 import validate_typed_function_body_0_3
from ailig.validator import canonical_hash


def _failure(phase: str, code: str, detail: str) -> dict[str, str]:
    return {"phase": phase, "code": code, "detail": detail}


def _classify(message: str) -> dict[str, str]:
    if "argument count" in message:
        return _failure("arguments", "wrong_arity", "argument count differs from parameters")
    if "$.arguments" in message or "base64url" in message or "UTF-8 capacity" in message or "u64 integer" in message or "must be boolean" in message:
        return _failure("arguments", "invalid_value", "argument does not inhabit its declared bounded type")
    if "execution limit" in message:
        return _failure("resources", "invalid_limit", "live capacity limit is outside the supported range")
    if "capacity exceeds" in message or "memory limit" in message:
        return _failure("resources", "capacity_exceeded", "declared live capacity exceeds the supplied limit")
    domain = "i64" if "i64" in message else "u64"
    if "division by zero" in message:
        return _failure(
            "execution",
            "division_by_zero",
            f"checked {domain} division has zero divisor",
        )
    if "arithmetic overflow" in message:
        return _failure(
            "execution",
            "arithmetic_overflow",
            f"checked {domain} arithmetic exceeded its domain",
        )
    return _failure("execution", "internal_error", "validated bounded execution failed unexpectedly")


def execute_typed_function_body_outcome_0_3(
    body: Any,
    arguments: Any,
    *,
    max_live_capacity_bytes: Any,
) -> dict[str, Any]:
    body_input_sha256 = canonical_hash(body)
    body_sha256 = body.get("body_sha256") if isinstance(body, dict) and isinstance(body.get("body_sha256"), str) else None
    failure = None; receipt = None
    try:
        validate_typed_function_body_0_3(body)
    except Exception:
        failure = _failure("validation", "invalid_body", "typed function body validation failed")
    if failure is None and (isinstance(max_live_capacity_bytes, bool) or not isinstance(max_live_capacity_bytes, int) or not 0 < max_live_capacity_bytes <= 2**63 - 1):
        failure = _failure("resources", "invalid_limit", "live capacity limit is outside the supported range")
    if failure is None and not isinstance(arguments, list):
        failure = _failure("arguments", "invalid_container", "arguments must be an array")
    if failure is None:
        try:
            receipt = execute_typed_function_body_0_3(body, arguments, max_live_capacity_bytes=max_live_capacity_bytes)
        except Exception as error:
            failure = _classify(str(error))
    unsigned: dict[str, Any] = {
        "schema": "ailig.bounded-execution-outcome/0.3",
        "body_input_sha256": body_input_sha256,
        "body_sha256": body_sha256,
        "arguments": arguments,
        "max_live_capacity_bytes": max_live_capacity_bytes,
        "status": "succeeded" if failure is None else "failed",
        "read_only": True,
    }
    unsigned["receipt" if failure is None else "failure"] = receipt if failure is None else failure
    return {**unsigned, "outcome_sha256": canonical_hash(unsigned)}


def validate_bounded_execution_outcome_0_3(
    outcome: Any,
    body: Any,
) -> dict[str, Any]:
    if not isinstance(outcome, dict):
        raise ValueError("outcome must be an object")
    expected = execute_typed_function_body_outcome_0_3(
        body,
        outcome.get("arguments"),
        max_live_capacity_bytes=outcome.get("max_live_capacity_bytes"),
    )
    if not equal(expected, outcome):
        raise ValueError("bounded execution outcome mismatch")
    return outcome