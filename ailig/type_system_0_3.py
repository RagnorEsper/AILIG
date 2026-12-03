"""Canonical bounded-value type descriptors for AILIG 0.3."""
from __future__ import annotations

from typing import Any

from ailig.validator import canonical_hash, validate_language_type_descriptor_0_3, _validate_type_node


def build_language_type_descriptor_0_3(
    profile: str, type_node: dict[str, Any]
) -> dict[str, Any]:
    _validate_type_node(type_node, profile, "$.type", version=3)
    unsigned = {
        "schema": "ailig.language-type-descriptor/0.3",
        "profile": profile,
        "type": type_node,
        "read_only": True,
    }
    return validate_language_type_descriptor_0_3(
        {**unsigned, "type_sha256": canonical_hash(unsigned)}
    )
