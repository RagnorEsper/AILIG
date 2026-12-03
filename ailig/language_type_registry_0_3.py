"""Independent semantic validator for the AILIG language type registry 0.3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ailig.validator import ValidationError


REGISTRY_PATH = Path(__file__).resolve().parent / "spec" / "LANGUAGE_TYPE_REGISTRY_0_3.json"
ALL_PROFILES = ["pure", "hosted", "systems", "freestanding"]
SYSTEM_PROFILES = ["systems", "freestanding"]
SLICE_PROFILES = ["hosted", "systems", "freestanding"]
PRIMITIVE_IDS = [
    "unit", "bool", "u8", "u16", "u32", "u64", "u128",
    "i8", "i16", "i32", "i64", "i128", "f32", "f64", "char", "address",
]
CONSTRUCTOR_IDS = [
    "array", "slice", "bytes", "string", "tuple", "record",
    "variant", "option", "result", "reference", "pointer", "function", "graph", "graph-ref",
]
PRIMITIVE_BITS = {
    "unit": 0,
    "bool": 1,
    "u8": 8,
    "u16": 16,
    "u32": 32,
    "u64": 64,
    "u128": 128,
    "i8": 8,
    "i16": 16,
    "i32": 32,
    "i64": 64,
    "i128": 128,
    "f32": 32,
    "f64": 64,
    "char": 32,
    "address": None,
}
PRIMITIVE_CLASSES = {
    "unit": "unit",
    "bool": "boolean",
    **{name: "integer" for name in ("u8", "u16", "u32", "u64", "u128", "i8", "i16", "i32", "i64", "i128")},
    "f32": "float",
    "f64": "float",
    "char": "unicode-scalar",
    "address": "target-address",
}
SIGNED_PRIMITIVES = {"i8", "i16", "i32", "i64", "i128", "f32", "f64"}
CONSTRUCTOR_PARAMETERS = {
    "graph": ["name:identifier", "capacity:u32", "body:recursive-graph-body"],
    "graph-ref": ["name:identifier", "capacity:u32", "body:recursive-graph-body"],
    "array": ["element:type", "length:u64"],
    "slice": ["element:type"],
    "bytes": ["max_bytes:u64"],
    "string": ["max_utf8_bytes:u64", "normalization:none"],
    "tuple": ["elements:type-list"],
    "record": ["fields:named-type-list"],
    "variant": ["cases:named-type-list"],
    "option": ["value:type"],
    "result": ["ok:type", "error:type"],
    "reference": ["region:region", "access:shared-or-unique", "target:type"],
    "pointer": ["address_space:address-space", "mutable:bool", "target:type"],
    "function": ["parameters:type-list", "result:type", "effects:effect-list", "abi:abi"],
}
FREEZE_CANDIDATE = {
    "profile": "pure",
    "status": "ready",
    "executable": {
        "primitive_types": ["bool", "u64", "i64"],
        "constructors": ["bytes", "string", "function"],
    },
    "not_frozen": {
        "primitive_types": [
            "unit", "u8", "u16", "u32", "u128", "i8", "i16", "i32", "i128",
            "f32", "f64", "char", "address",
        ],
        "constructors": [
            "array", "slice", "tuple", "record", "variant", "option",
            "result", "reference", "pointer", "graph", "graph-ref",
        ],
    },
}


def _object(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError(path, "expected object")
    return value


def _array(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValidationError(path, "expected array")
    return value


def _exact_keys(value: dict[str, Any], path: str, expected: set[str]) -> None:
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ValidationError(path, f"invalid keys; missing={missing}, extra={extra}")


def _string_list(value: Any, path: str) -> list[str]:
    items = _array(value, path)
    for index, item in enumerate(items):
        if not isinstance(item, str):
            raise ValidationError(f"{path}[{index}]", "expected string")
    if len(items) != len(set(items)):
        raise ValidationError(path, "entries must be unique")
    return items


def _validate_primitives(raw: Any) -> None:
    primitives = _array(raw, "$.primitive_types")
    ids = [item.get("id") if isinstance(item, dict) else None for item in primitives]
    if ids != PRIMITIVE_IDS:
        raise ValidationError("$.primitive_types", "primitive types must use the canonical order and closed set")
    for index, raw_item in enumerate(primitives):
        path = f"$.primitive_types[{index}]"
        item = _object(raw_item, path)
        _exact_keys(item, path, {"id", "class", "bits", "signed", "profiles"})
        identity = item["id"]
        expected_profiles = SYSTEM_PROFILES if identity == "address" else ALL_PROFILES
        if item["class"] != PRIMITIVE_CLASSES[identity]:
            raise ValidationError(f"{path}.class", "primitive class mismatch")
        if item["bits"] != PRIMITIVE_BITS[identity] or isinstance(item["bits"], bool):
            raise ValidationError(f"{path}.bits", "primitive width mismatch")
        if item["signed"] is not (identity in SIGNED_PRIMITIVES):
            raise ValidationError(f"{path}.signed", "primitive signedness mismatch")
        if _string_list(item["profiles"], f"{path}.profiles") != expected_profiles:
            raise ValidationError(f"{path}.profiles", "primitive profile set or order mismatch")


def _validate_constructors(raw: Any) -> None:
    constructors = _array(raw, "$.constructors")
    ids = [item.get("id") if isinstance(item, dict) else None for item in constructors]
    if ids != CONSTRUCTOR_IDS:
        raise ValidationError("$.constructors", "constructors must use the canonical order and closed set")
    for index, raw_item in enumerate(constructors):
        path = f"$.constructors[{index}]"
        item = _object(raw_item, path)
        identity = item["id"]
        bounded = identity in {"bytes", "string"}
        expected_keys = {"id", "profiles", "parameters", "sized"}
        if bounded:
            expected_keys.add("resource_bound")
        _exact_keys(item, path, expected_keys)
        expected_profiles = (
            SYSTEM_PROFILES
            if identity == "pointer"
            else SLICE_PROFILES
            if identity == "slice"
            else ALL_PROFILES
        )
        if _string_list(item["profiles"], f"{path}.profiles") != expected_profiles:
            raise ValidationError(f"{path}.profiles", "constructor profile set or order mismatch")
        if _string_list(item["parameters"], f"{path}.parameters") != CONSTRUCTOR_PARAMETERS[identity]:
            raise ValidationError(f"{path}.parameters", "constructor parameters mismatch")
        if item["sized"] is not (identity != "slice"):
            raise ValidationError(f"{path}.sized", "constructor sized flag mismatch")
        if bounded and item["resource_bound"] != "declared-capacity":
            raise ValidationError(f"{path}.resource_bound", "bounded values must charge declared capacity")


def _validate_freeze_candidate(raw: Any) -> None:
    candidate = _object(raw, "$.freeze_candidate")
    _exact_keys(candidate, "$.freeze_candidate", {"profile", "status", "executable", "not_frozen"})
    if candidate != FREEZE_CANDIDATE:
        raise ValidationError("$.freeze_candidate", "freeze candidate does not match the reviewed R1 subset")
    primitive_partition = (
        set(candidate["executable"]["primitive_types"])
        | set(candidate["not_frozen"]["primitive_types"])
    )
    constructor_partition = (
        set(candidate["executable"]["constructors"])
        | set(candidate["not_frozen"]["constructors"])
    )
    if primitive_partition != set(PRIMITIVE_IDS):
        raise ValidationError("$.freeze_candidate", "primitive partition is incomplete")
    if constructor_partition != set(CONSTRUCTOR_IDS):
        raise ValidationError("$.freeze_candidate", "constructor partition is incomplete")


def validate_language_type_registry_0_3(value: Any) -> dict[str, Any]:
    item = _object(value, "$")
    _exact_keys(
        item,
        "$",
        {
            "schema",
            "supersedes",
            "integer_semantics",
            "primitive_types",
            "constructors",
            "layout",
            "floating_point",
            "limits",
            "freeze_candidate",
        },
    )
    if item["schema"] != "ailig.language-type-registry/0.3":
        raise ValidationError("$.schema", "unsupported language type registry")
    if item["supersedes"] != "ailig.language-type-registry/0.2":
        raise ValidationError("$.supersedes", "registry must explicitly supersede 0.2")
    if item["integer_semantics"] != {
        "default_overflow": "checked",
        "explicit_modes": ["checked", "saturating", "wrapping"],
        "implicit_numeric_conversion": False,
    }:
        raise ValidationError("$.integer_semantics", "integer semantics mismatch")
    _validate_primitives(item["primitive_types"])
    _validate_constructors(item["constructors"])
    if item["layout"] != {
        "default_record_layout": "semantic",
        "explicit_layout_profiles": ["systems", "freestanding"],
        "endianness": "target-explicit-at-boundary",
        "packing": "explicit-only",
        "uninitialized_values": "forbidden-by-default",
    }:
        raise ValidationError("$.layout", "layout policy mismatch")
    if item["floating_point"] != {
        "portable_default": "forbidden",
        "required_modes": ["strict-ieee", "reproducible-soft", "target-native"],
        "nan_payload_identity": False,
    }:
        raise ValidationError("$.floating_point", "floating-point policy mismatch")
    if item["limits"] != {
        "maximum_type_depth": 128,
        "maximum_record_fields": 65536,
        "maximum_variant_cases": 65536,
        "maximum_tuple_elements": 65536,
        "maximum_array_length": 18446744073709551615,
        "maximum_bounded_bytes": 1048576,
        "maximum_bounded_string_utf8_bytes": 1048576,
    }:
        raise ValidationError("$.limits", "registry limits mismatch")
    _validate_freeze_candidate(item["freeze_candidate"])
    return item


def load_language_type_registry_0_3(path: Path = REGISTRY_PATH) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValidationError("$", f"invalid registry JSON: {error}") from error
    return validate_language_type_registry_0_3(value)
