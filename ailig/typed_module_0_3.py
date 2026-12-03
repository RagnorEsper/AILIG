"""Canonical AILIG 0.3 typed module interfaces."""
from __future__ import annotations

from typing import Any

from ailig.validator import canonical_hash, validate_typed_module_interface_0_3


def build_typed_module_interface_0_3(
    module: str,
    profile: str,
    types: list[dict[str, Any]],
    functions: list[dict[str, Any]],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.typed-module-interface/0.3",
        "module": module,
        "profile": profile,
        "types": types,
        "functions": functions,
        "read_only": True,
    }
    return validate_typed_module_interface_0_3(
        {**unsigned, "module_sha256": canonical_hash(unsigned)}
    )
