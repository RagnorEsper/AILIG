"""Dependency-free canonical bytes and validation errors, shared by all AILIG APIs.

Shared with the bootstrap validator so standalone reference conformance uses
the identical valid-JSON byte contract and error class.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


class ValidationError(ValueError):
    """An AILIG validation failure with a stable JSON-style path."""

    def __init__(self, path: str, message: str):
        self.path = path
        self.message = message
        super().__init__(f"{path}: {message}")


def canonical_bytes(value: Any) -> bytes:
    _reject_floats(value, "$")
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def canonical_hash(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _reject_floats(value: Any, path: str) -> None:
    if isinstance(value, float):
        raise ValidationError(path, "floating-point numbers are forbidden in AILIG 0.1")
    if isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _reject_floats(item, f"{path}[{index}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise ValidationError(path, "canonical object keys must be strings")
            _reject_floats(item, f"{path}.{key}")
