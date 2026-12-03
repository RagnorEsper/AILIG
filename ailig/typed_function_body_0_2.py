"""Canonical SSA function bodies for AILIG CIR 0.2."""
from __future__ import annotations

from typing import Any

from ailig.validator import canonical_hash, validate_typed_function_body


def build_typed_function_body(
    interface: dict[str, Any],
    function: str,
    parameters: list[dict[str, Any]],
    operations: list[dict[str, Any]],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.typed-function-body/0.2",
        "interface": interface,
        "function": function,
        "parameters": parameters,
        "operations": operations,
        "read_only": True,
    }
    return validate_typed_function_body(
        {**unsigned, "body_sha256": canonical_hash(unsigned)}
    )
