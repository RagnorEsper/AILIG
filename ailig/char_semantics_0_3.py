"""Normative Unicode scalar semantics for AILIG char 0.3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ailig.validator import ValidationError, canonical_hash

SURROGATE_MIN = 0xD800
SURROGATE_MAX = 0xDFFF
UNICODE_MAX = 0x10FFFF
VECTORS_PATH = Path(__file__).resolve().parent / "conformance" / "char_semantics_0_3.json"


def is_unicode_scalar_0_3(code_point: Any) -> bool:
    return (
        isinstance(code_point, int)
        and not isinstance(code_point, bool)
        and 0 <= code_point <= UNICODE_MAX
        and not SURROGATE_MIN <= code_point <= SURROGATE_MAX
    )


def validate_char_value_0_3(value: Any, path: str = "$") -> str:
    if not isinstance(value, str) or len(value) != 1:
        raise ValidationError(path, "char value must contain exactly one Unicode scalar")
    code_point = ord(value)
    if not is_unicode_scalar_0_3(code_point):
        raise ValidationError(path, "char value must not be a surrogate")
    return value


def char_to_u32_0_3(value: Any, path: str = "$") -> int:
    return ord(validate_char_value_0_3(value, path))


def char_from_u32_0_3(code_point: Any, path: str = "$") -> dict[str, Any]:
    if (
        isinstance(code_point, bool)
        or not isinstance(code_point, int)
        or not 0 <= code_point <= 0xFFFFFFFF
    ):
        raise ValidationError(path, "char.from-u32 requires a u32 value")
    if not is_unicode_scalar_0_3(code_point):
        return {"case": "none"}
    return {"case": "some", "value": chr(code_point)}


def compare_char_0_3(opcode: str, left: Any, right: Any, path: str = "$") -> bool:
    left_scalar = char_to_u32_0_3(left, f"{path}.left")
    right_scalar = char_to_u32_0_3(right, f"{path}.right")
    operations = {
        "char.eq": left_scalar == right_scalar,
        "char.lt": left_scalar < right_scalar,
        "char.le": left_scalar <= right_scalar,
        "char.gt": left_scalar > right_scalar,
        "char.ge": left_scalar >= right_scalar,
    }
    if opcode not in operations:
        raise ValidationError(path, f"unsupported char comparison {opcode}")
    return operations[opcode]


def load_and_validate_char_vectors_0_3(
    path: Path = VECTORS_PATH,
) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValidationError("$", f"invalid char conformance vectors: {error}") from error
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "valid",
        "invalid_code_points",
        "comparisons",
        "vectors_sha256",
    }:
        raise ValidationError("$", "char conformance vector members differ")
    if value["schema"] != "ailig.char-conformance/0.3":
        raise ValidationError("$.schema", "unsupported char conformance vectors")
    unsigned = {key: member for key, member in value.items() if key != "vectors_sha256"}
    if value["vectors_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.vectors_sha256", "char conformance canonical hash mismatch")
    for index, vector in enumerate(value["valid"]):
        observed = validate_char_value_0_3(vector.get("value"), f"$.valid[{index}].value")
        if char_to_u32_0_3(observed) != vector.get("code_point"):
            raise ValidationError(f"$.valid[{index}]", "char/code-point pair mismatch")
    for index, code_point in enumerate(value["invalid_code_points"]):
        if is_unicode_scalar_0_3(code_point):
            raise ValidationError(f"$.invalid_code_points[{index}]", "expected invalid scalar")
    for index, vector in enumerate(value["comparisons"]):
        for suffix in ("eq", "lt", "le", "gt", "ge"):
            observed = compare_char_0_3(
                f"char.{suffix}",
                vector.get("left"),
                vector.get("right"),
                f"$.comparisons[{index}]",
            )
            if observed is not vector.get(suffix):
                raise ValidationError(
                    f"$.comparisons[{index}].{suffix}",
                    "comparison expectation mismatch",
                )
    return value
