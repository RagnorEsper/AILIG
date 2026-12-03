"""Atomic compile, bind, budget and execute transaction for AILIG-G 0.2."""

from __future__ import annotations

from typing import Any

from ailig.g_function_source_map_0_2 import (
    compile_g_function_with_source_map_0_2,
    validate_g_function_source_map_0_2,
)
from ailig.linked_execution_outcome_0_2 import (
    build_linked_execution_limits_0_2,
    execute_linked_module_outcome_0_2,
    validate_linked_execution_limits_0_2,
    validate_linked_execution_outcome_0_2,
)
from ailig.linked_execution_requirements_0_2 import (
    build_linked_execution_requirements_0_2,
    validate_linked_execution_requirements_0_2,
)
from ailig.linked_module_0_2 import build_linked_module_0_2, validate_linked_module_0_2
from ailig.validator import ValidationError, canonical_hash


class GFunctionTransactionError(ValueError):
    def __init__(self, phase: str, code: str, message: str):
        self.phase = phase
        self.code = code
        self.message = message
        super().__init__(f"{phase}:{code}: {message}")


def validate_g_function_transaction_error_0_2(value: Any) -> dict[str, Any]:
    expected = {
        "schema", "phase", "code", "message", "diagnostic", "retryable",
        "read_only", "error_sha256",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "invalid function transaction error members")
    if (
        value["schema"] != "ailig.g-function-transaction-error/0.2"
        or not isinstance(value["phase"], str)
        or not isinstance(value["code"], str)
        or not isinstance(value["message"], str)
        or value["retryable"] is not False
        or value["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported function transaction error")
    if value["phase"] == "g-parse":
        diagnostic = value["diagnostic"]
        if (
            not isinstance(diagnostic, dict)
            or diagnostic.get("schema") != "ailig.diagnostic/0.1"
            or diagnostic.get("phase") != value["phase"]
            or diagnostic.get("code") != value["code"]
            or diagnostic.get("message") != value["message"]
        ):
            raise ValidationError("$.diagnostic", "compile diagnostic differs from error")
    elif value["diagnostic"] is not None:
        raise ValidationError("$.diagnostic", "pipeline error cannot contain diagnostic")
    unsigned = {key: member for key, member in value.items() if key != "error_sha256"}
    if value["error_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.error_sha256", "transaction error identity mismatch")
    return value


def build_g_function_transaction_error_0_2(error: Exception) -> dict[str, Any]:
    from ailig.g_parser import GSyntaxError
    if isinstance(error, GSyntaxError):
        phase, code, message, diagnostic = "g-parse", error.code, error.message, error.as_dict()
    elif isinstance(error, GFunctionTransactionError):
        phase, code, message, diagnostic = error.phase, error.code, error.message, None
    else:
        raise TypeError("unsupported function transaction error")
    unsigned = {
        "schema": "ailig.g-function-transaction-error/0.2",
        "phase": phase, "code": code, "message": message,
        "diagnostic": diagnostic, "retryable": False, "read_only": True,
    }
    return validate_g_function_transaction_error_0_2(
        {**unsigned, "error_sha256": canonical_hash(unsigned)}
    )


def validate_g_function_transaction_result_0_2(value: Any) -> dict[str, Any]:
    expected = {"schema", "status", "transaction", "error", "read_only", "result_sha256"}
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "invalid function transaction result members")
    if value["schema"] != "ailig.g-function-transaction-result/0.2" or value["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported function transaction result")
    if value["status"] == "succeeded":
        if value["error"] is not None:
            raise ValidationError("$.error", "successful result cannot contain error")
        validate_g_function_transaction_0_2(value["transaction"])
    elif value["status"] == "failed":
        if value["transaction"] is not None:
            raise ValidationError("$.transaction", "failed result cannot contain transaction")
        validate_g_function_transaction_error_0_2(value["error"])
    else:
        raise ValidationError("$.status", "unknown function transaction result status")
    unsigned = {key: member for key, member in value.items() if key != "result_sha256"}
    if value["result_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.result_sha256", "transaction result identity mismatch")
    return value


def run_g_function_transaction_0_2(
    source: str,
    *,
    source_name: str,
    entrypoint: str,
    arguments: list[dict[str, Any]],
) -> dict[str, Any]:
    try:
        transaction = compile_link_execute_g_function_0_2(
            source, source_name=source_name, entrypoint=entrypoint, arguments=arguments
        )
        status, error = "succeeded", None
    except Exception as caught:
        from ailig.g_parser import GSyntaxError
        if not isinstance(caught, (GSyntaxError, GFunctionTransactionError)):
            caught = GFunctionTransactionError("pipeline", "internal_failure", str(caught))
        transaction, status, error = None, "failed", build_g_function_transaction_error_0_2(caught)
    unsigned = {
        "schema": "ailig.g-function-transaction-result/0.2",
        "status": status, "transaction": transaction, "error": error, "read_only": True,
    }
    return validate_g_function_transaction_result_0_2(
        {**unsigned, "result_sha256": canonical_hash(unsigned)}
    )


def run_g_function_values_0_2(
    source: str,
    *,
    source_name: str,
    entrypoint: str,
    values: list[Any],
) -> dict[str, Any]:
    try:
        from ailig.g_function_parser_0_2 import compile_g_function_0_2
        _, bodies = compile_g_function_0_2(source)
        body = bodies.get(entrypoint)
        if body is None:
            raise GFunctionTransactionError(
                "entrypoint", "entrypoint_not_exported",
                "entrypoint is not exported by linked module",
            )
        parameters = body["parameters"]
        arguments = []
        for index, value in enumerate(values):
            if index < len(parameters):
                parameter = parameters[index]
                name, identity = parameter["name"], parameter["type_sha256"]
            else:
                name, identity = f"extra-{index:03d}", "0" * 64
            arguments.append({"name": name, "type_sha256": identity, "value": value})
    except Exception as caught:
        from ailig.g_parser import GSyntaxError
        if not isinstance(caught, (GSyntaxError, GFunctionTransactionError)):
            caught = GFunctionTransactionError("arguments", "argument_derivation_failed", str(caught))
        error = build_g_function_transaction_error_0_2(caught)
        unsigned = {
            "schema": "ailig.g-function-transaction-result/0.2",
            "status": "failed", "transaction": None, "error": error, "read_only": True,
        }
        return validate_g_function_transaction_result_0_2(
            {**unsigned, "result_sha256": canonical_hash(unsigned)}
        )
    return run_g_function_transaction_0_2(
        source, source_name=source_name, entrypoint=entrypoint, arguments=arguments
    )


def validate_g_function_transaction_0_2(value: Any) -> dict[str, Any]:
    expected = {
        "schema", "source_map", "linked", "requirements", "limits",
        "outcome", "read_only", "transaction_sha256",
    }
    if not isinstance(value, dict) or set(value) != expected:
        raise ValidationError("$", "invalid function transaction members")
    if value["schema"] != "ailig.g-function-transaction/0.2" or value["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported function transaction")
    linked = validate_linked_module_0_2(value["linked"])
    bodies = {body["function"]: body for body in linked["bodies"]}
    validate_g_function_source_map_0_2(
        value["source_map"], interface=linked["interface"], bodies=bodies
    )
    requirements = validate_linked_execution_requirements_0_2(value["requirements"])
    limits = validate_linked_execution_limits_0_2(value["limits"])
    outcome = validate_linked_execution_outcome_0_2(value["outcome"])
    if (
        requirements["linked_sha256"] != linked["linked_sha256"]
        or outcome["linked_sha256"] != linked["linked_sha256"]
        or outcome["limits"] != limits
    ):
        raise ValidationError("$.linked", "transaction artifact bindings differ")
    requirement = next((item for item in requirements["entrypoints"] if item["name"] == outcome["entrypoint"]), None)
    pairs = () if requirement is None else (
        ("max_call_depth", "call_depth"), ("max_operations", "operations"),
        ("max_trace_entries", "trace_entries"), ("max_argument_bytes", "argument_bytes"),
        ("max_live_value_bytes", "peak_live_value_bytes"),
    )
    if requirement is None or any(limits[limit] != requirement[required] for limit, required in pairs):
        raise ValidationError("$.limits", "limits differ from exact requirements")
    unsigned = {key: member for key, member in value.items() if key != "transaction_sha256"}
    if value["transaction_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.transaction_sha256", "transaction identity mismatch")
    return value


def compile_link_execute_g_function_0_2(
    source: str,
    *,
    source_name: str,
    entrypoint: str,
    arguments: list[dict[str, Any]],
) -> dict[str, Any]:
    interface, bodies, source_map = compile_g_function_with_source_map_0_2(
        source, source_name=source_name
    )
    linked = build_linked_module_0_2(interface, bodies)
    requirements = build_linked_execution_requirements_0_2(linked)
    requirement = next(
        (
            item
            for item in requirements["entrypoints"]
            if item["name"] == entrypoint
        ),
        None,
    )
    if requirement is None:
        raise GFunctionTransactionError(
            "entrypoint", "entrypoint_not_exported",
            "entrypoint is not exported by linked module",
        )
    limits = build_linked_execution_limits_0_2(
        max_call_depth=requirement["call_depth"],
        max_operations=requirement["operations"],
        max_trace_entries=requirement["trace_entries"],
        max_argument_bytes=requirement["argument_bytes"],
        max_live_value_bytes=requirement["peak_live_value_bytes"],
    )
    outcome = execute_linked_module_outcome_0_2(
        linked, entrypoint, arguments, limits
    )
    unsigned = {
        "schema": "ailig.g-function-transaction/0.2",
        "source_map": source_map,
        "linked": linked,
        "requirements": requirements,
        "limits": limits,
        "outcome": outcome,
        "read_only": True,
    }
    return validate_g_function_transaction_0_2(
        {**unsigned, "transaction_sha256": canonical_hash(unsigned)}
    )
