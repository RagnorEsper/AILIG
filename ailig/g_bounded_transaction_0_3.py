"""Total source-to-outcome transaction for bounded AILIG-G 0.3."""
from __future__ import annotations

import hashlib
from typing import Any

from ailig.memory_json_0_4 import equal
from ailig.bounded_execution_outcome_0_3 import execute_typed_function_body_outcome_0_3
from ailig.g_bounded_parser_0_3 import BoundedSyntaxError, compile_g_bounded_0_3
from ailig.g_bounded_source_map_0_3 import build_g_bounded_source_map_0_3
from ailig.validator import canonical_hash


def run_g_bounded_transaction_0_3(
    source: str,
    source_name: str,
    entrypoint: str,
    arguments: Any,
    max_live_capacity_bytes: Any,
) -> dict[str, Any]:
    base = {
        "schema": "ailig.g-bounded-transaction/0.3",
        "source_name": source_name,
        "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
        "entrypoint": entrypoint,
        "arguments": arguments,
        "max_live_capacity_bytes": max_live_capacity_bytes,
        "read_only": True,
    }
    try:
        interface, bodies = compile_g_bounded_0_3(source)
        source_map = build_g_bounded_source_map_0_3(source, source_name, interface, bodies)
        compilation = {"status": "succeeded", "interface": interface, "bodies": bodies, "source_map": source_map}
    except BoundedSyntaxError as error:
        compilation = {"status": "failed", "diagnostic": error.as_value()}
        unsigned = {**base, "status": "failed", "compilation": compilation, "execution": {"status": "skipped", "reason": "compile_failed"}}
        return {**unsigned, "transaction_sha256": canonical_hash(unsigned)}
    except Exception as error:
        compilation = {"status": "failed", "diagnostic": {"schema": "ailig.g-diagnostic/0.3", "line": 1, "column": 1, "code": "compilation_failed", "message": str(error)}}
        unsigned = {**base, "status": "failed", "compilation": compilation, "execution": {"status": "skipped", "reason": "compile_failed"}}
        return {**unsigned, "transaction_sha256": canonical_hash(unsigned)}
    if entrypoint not in bodies:
        execution = {"status": "skipped", "reason": "unknown_entrypoint"}
        status = "failed"
    else:
        execution = execute_typed_function_body_outcome_0_3(bodies[entrypoint], arguments, max_live_capacity_bytes=max_live_capacity_bytes)
        status = execution["status"]
    unsigned = {**base, "status": status, "compilation": compilation, "execution": execution}
    return {**unsigned, "transaction_sha256": canonical_hash(unsigned)}


def validate_g_bounded_transaction_0_3(value: Any, source: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("transaction must be object")
    expected = run_g_bounded_transaction_0_3(source, value.get("source_name"), value.get("entrypoint"), value.get("arguments"), value.get("max_live_capacity_bytes"))
    if not equal(expected, value):
        raise ValueError("bounded source transaction mismatch")
    return value
