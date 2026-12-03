"""Canonical AILIG 0.2 typed module interfaces."""
from __future__ import annotations

from typing import Any

from ailig.validator import canonical_hash, validate_typed_module_interface


def build_typed_module_interface(
    module: str,
    profile: str,
    types: list[dict[str, Any]],
    functions: list[dict[str, Any]],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.typed-module-interface/0.2",
        "module": module,
        "profile": profile,
        "types": types,
        "functions": functions,
        "read_only": True,
    }
    return validate_typed_module_interface(
        {**unsigned, "module_sha256": canonical_hash(unsigned)}
    )
