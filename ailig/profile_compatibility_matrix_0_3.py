"""Deterministic validator for the AILIG four-profile compatibility freeze 0.3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ailig.memory_json_0_4 import equal
from ailig.validator import ValidationError

ROOT = Path(__file__).resolve().parent
MATRIX_PATH = ROOT / "spec" / "PROFILE_COMPATIBILITY_MATRIX_0_3.json"
PROFILE_REGISTRY_PATH = ROOT / "spec" / "LANGUAGE_PROFILE_REGISTRY_0_2.json"
TYPE_REGISTRY_PATH = ROOT / "spec" / "LANGUAGE_TYPE_REGISTRY_0_3.json"
OPERATION_REGISTRY_PATH = ROOT / "spec" / "OPERATION_REGISTRY_0_3.json"

CORE_PRIMITIVES = [
    "bool", "u8", "u16", "u32", "u64", "u128",
    "i8", "i16", "i32", "i64", "i128",
]
CORE_CONSTRUCTORS = [
    "array", "bytes", "string", "tuple", "record",
    "variant", "option", "result", "function",
]
CORE_ADMISSION_SETS = ["structured_block_0_3", "structured_terminator_0_3"]
DEFERRED_SUBJECTS = {
    "pure": [],
    "hosted": ["hosted-capability-abi"],
    "systems": ["reference-pointer-slice", "systems-effects"],
    "freestanding": ["freestanding-backend", "reference-pointer-slice", "systems-effects"],
}


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValidationError(str(path), f"invalid JSON: {error}") from error
    if not isinstance(value, dict):
        raise ValidationError(str(path), "expected object")
    return value


def _requires_closure(profile_id: str, profiles: list[dict[str, Any]]) -> set[str]:
    by_id = {item["id"]: item for item in profiles}
    seen = {profile_id}
    pending = [profile_id]
    while pending:
        current = pending.pop()
        for required in by_id[current]["requires"]:
            if required not in seen:
                seen.add(required)
                pending.append(required)
    return seen


def build_profile_compatibility_matrix_0_3() -> dict[str, Any]:
    profile_registry = _read(PROFILE_REGISTRY_PATH)
    type_registry = _read(TYPE_REGISTRY_PATH)
    operation_registry = _read(OPERATION_REGISTRY_PATH)

    profiles = profile_registry["profiles"]
    profile_ids = [item["id"] for item in profiles]
    if profile_ids != ["pure", "hosted", "systems", "freestanding"]:
        raise ValidationError("$.profiles", "unexpected normative profile order")

    primitive_by_id = {item["id"]: item for item in type_registry["primitive_types"]}
    constructor_by_id = {item["id"]: item for item in type_registry["constructors"]}
    all_profiles = set(profile_ids)

    for identity in CORE_PRIMITIVES:
        if identity not in primitive_by_id:
            raise ValidationError("$.shared_core.primitive_types", f"unknown primitive {identity}")
        if set(primitive_by_id[identity]["profiles"]) != all_profiles:
            raise ValidationError("$.shared_core.primitive_types", f"{identity} is not shared by all profiles")
    for identity in CORE_CONSTRUCTORS:
        if identity not in constructor_by_id:
            raise ValidationError("$.shared_core.constructors", f"unknown constructor {identity}")
        if set(constructor_by_id[identity]["profiles"]) != all_profiles:
            raise ValidationError("$.shared_core.constructors", f"{identity} is not shared by all profiles")

    admissions = operation_registry["admission_sets"]
    core_operations = sorted(
        {
            name
            for admission in CORE_ADMISSION_SETS
            for name in admissions[admission]
        }
    )
    for name in core_operations:
        definition = operation_registry["operations"][name]
        if definition["effects"]:
            raise ValidationError("$.shared_core.operations", f"{name} is effectful")
        if set(definition["profiles"]) != all_profiles:
            raise ValidationError("$.shared_core.operations", f"{name} is not shared by all profiles")

    profile_rows = []
    for profile in profiles:
        identity = profile["id"]
        deferred_operations = sorted(
            name
            for name, definition in operation_registry["operations"].items()
            if identity in definition["profiles"] and name not in core_operations
        )
        deferred_effects = sorted(
            {
                effect
                for name in deferred_operations
                for effect in operation_registry["operations"][name]["effects"]
            }
        )
        profile_rows.append(
            {
                "id": identity,
                "requires": profile["requires"],
                "ambient_authority": profile["ambient_authority"],
                "os_required": profile["os_required"],
                "unsafe_allowed": profile["unsafe_allowed"],
                "frozen_extensions": {
                    "primitive_types": [],
                    "constructors": [],
                    "operations": [],
                    "effects": [],
                },
                "deferred_operations": deferred_operations,
                "deferred_effects": deferred_effects,
                "deferred_subjects": DEFERRED_SUBJECTS[identity].copy(),
            }
        )

    embedding = [
        {
            "source": source,
            "targets": [
                target
                for target in profile_ids
                if source in _requires_closure(target, profiles)
            ],
        }
        for source in profile_ids
    ]

    return {
        "schema": "ailig.profile-compatibility-matrix/0.3",
        "status": "frozen",
        "authorities": {
            "profile_registry": profile_registry["schema"],
            "type_registry": type_registry["schema"],
            "operation_registry": operation_registry["schema"],
        },
        "shared_core": {
            "primitive_types": CORE_PRIMITIVES.copy(),
            "constructors": CORE_CONSTRUCTORS.copy(),
            "operation_admission_sets": CORE_ADMISSION_SETS.copy(),
            "operations": core_operations,
            "effects": [],
        },
        "deferred_types": {
            "primitive_types": [
                item["id"]
                for item in type_registry["primitive_types"]
                if item["id"] not in CORE_PRIMITIVES
            ],
            "constructors": [
                item["id"]
                for item in type_registry["constructors"]
                if item["id"] not in CORE_CONSTRUCTORS
            ],
        },
        "profiles": profile_rows,
        "embedding": embedding,
        "freeze_policy": {
            "profile_specific_extensions": "deferred-until-separately-promoted",
            "narrower_semantics": "preserved",
            "unknown_feature": "rejected",
        },
    }


def validate_profile_compatibility_matrix_0_3(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError("$", "expected object")
    expected = build_profile_compatibility_matrix_0_3()
    if not equal(expected, value):
        raise ValidationError("$", "profile compatibility matrix differs from live authorities")
    return value


def load_profile_compatibility_matrix_0_3(
    path: Path = MATRIX_PATH,
) -> dict[str, Any]:
    value = _read(path)
    return validate_profile_compatibility_matrix_0_3(value)


def assert_profile_compatibility_matrix_0_3_synced() -> None:
    load_profile_compatibility_matrix_0_3()


if __name__ == "__main__":
    print(json.dumps(build_profile_compatibility_matrix_0_3(), indent=2))
