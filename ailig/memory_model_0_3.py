"""Canonical target, region, loan and layout contract for AILIG memory 0.3."""

from __future__ import annotations

from typing import Any

from ailig.validator import ValidationError, canonical_hash

MEMORY_UNSAFE_OPERATIONS_0_3 = frozenset(
    {
        "memory.assume-initialized",
        "memory.pointer-dereference",
        "memory.raw-cast",
        "memory.volatile-read",
        "memory.volatile-write",
    }
)


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _identifier(value: Any, path: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 96
        or value[0] not in "abcdefghijklmnopqrstuvwxyz"
        or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789._-" for character in value)
    ):
        _fail(path, "invalid identifier")
    return value


def _unsigned(value: Any, path: str, *, positive: bool = False) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < int(positive)
        or value > 2**64 - 1
    ):
        _fail(path, "invalid unsigned integer")
    return value


def validate_memory_model_0_3(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "profile", "target", "regions", "loans", "layouts",
        "unsafe_operations", "read_only", "memory_sha256",
    }:
        _fail("$", "memory model members differ")
    if (
        value["schema"] != "ailig.memory-model/0.3"
        or value["profile"] not in {"pure", "hosted", "systems", "freestanding"}
        or value["read_only"] is not True
    ):
        _fail("$.schema", "unsupported memory model")
    target = value["target"]
    if not isinstance(target, dict) or set(target) != {
        "pointer_bits", "endianness", "maximum_alignment"
    }:
        _fail("$.target", "target members differ")
    if target["pointer_bits"] not in {32, 64}:
        _fail("$.target.pointer_bits", "must be 32 or 64")
    if target["endianness"] not in {"little", "big"}:
        _fail("$.target.endianness", "unsupported endianness")
    maximum_alignment = _unsigned(
        target["maximum_alignment"], "$.target.maximum_alignment", positive=True
    )
    if maximum_alignment & (maximum_alignment - 1):
        _fail("$.target.maximum_alignment", "alignment must be a power of two")

    if not isinstance(value["regions"], list) or not value["regions"]:
        _fail("$.regions", "must be a nonempty array")
    regions: dict[str, dict[str, Any]] = {}
    region_names = []
    allowed_region_combinations = {
        ("stack", "lexical", "implicit-stack"),
        ("static", "static", "static-image"),
        ("heap", "dynamic", "capability"),
        ("device", "external", "external"),
    }
    for index, region in enumerate(value["regions"]):
        path = f"$.regions[{index}]"
        if not isinstance(region, dict) or set(region) != {
            "name", "storage", "lifetime", "access", "initialization",
            "allocation", "unsafe",
        }:
            _fail(path, "region members differ")
        name = _identifier(region["name"], f"{path}.name")
        region_names.append(name)
        if (
            (region["storage"], region["lifetime"], region["allocation"])
            not in allowed_region_combinations
            or region["access"] not in {"shared", "unique"}
            or region["initialization"] not in {
                "initialized", "zeroed", "uninitialized"
            }
            or not isinstance(region["unsafe"], bool)
        ):
            _fail(path, "invalid region policy")
        requires_unsafe = (
            region["storage"] == "device"
            or region["initialization"] == "uninitialized"
        )
        if requires_unsafe != region["unsafe"]:
            _fail(f"{path}.unsafe", "unsafe marker differs from region policy")
        if region["unsafe"] and value["profile"] not in {"systems", "freestanding"}:
            _fail(path, "unsafe region is unavailable in this profile")
        regions[name] = region
    if region_names != sorted(set(region_names)):
        _fail("$.regions", "region names must be unique and sorted")

    if not isinstance(value["loans"], list):
        _fail("$.loans", "must be an array")
    loan_names = []
    has_unsafe_loan = False
    for index, loan in enumerate(value["loans"]):
        path = f"$.loans[{index}]"
        if not isinstance(loan, dict) or set(loan) != {
            "name", "region", "access", "lifetime", "unsafe"
        }:
            _fail(path, "loan members differ")
        name = _identifier(loan["name"], f"{path}.name")
        region = loan["region"]
        access = loan["access"]
        loan_names.append(name)
        if region not in regions:
            _fail(f"{path}.region", "unknown region")
        if access == "unique" and regions[region]["access"] != "unique":
            _fail(
                f"{path}.access",
                "unique loan requires a unique region",
            )
        if (
            access not in {"shared", "unique", "raw"}
            or loan["lifetime"] != "lexical"
            or not isinstance(loan["unsafe"], bool)
        ):
            _fail(path, "invalid loan policy")
        if (access == "raw") != loan["unsafe"]:
            _fail(f"{path}.unsafe", "raw access requires explicit unsafe")
        if loan["unsafe"] and value["profile"] not in {"systems", "freestanding"}:
            _fail(path, "unsafe loan is unavailable in this profile")
        has_unsafe_loan = has_unsafe_loan or loan["unsafe"]
    if loan_names != sorted(set(loan_names)):
        _fail("$.loans", "loan names must be unique and sorted")
    # Loan declarations may share a region. The temporal program rejects only
    # overlapping active safe loans, allowing provably disjoint reuse.

    if not isinstance(value["layouts"], list):
        _fail("$.layouts", "must be an array")
    layout_types = []
    has_unsafe_layout = False
    for index, layout in enumerate(value["layouts"]):
        path = f"$.layouts[{index}]"
        if not isinstance(layout, dict) or set(layout) != {
            "type_sha256", "size_bytes", "alignment", "endianness",
            "representation", "unsafe",
        }:
            _fail(path, "layout members differ")
        identity = layout["type_sha256"]
        if (
            not isinstance(identity, str)
            or len(identity) != 64
            or any(character not in "0123456789abcdef" for character in identity)
        ):
            _fail(f"{path}.type_sha256", "invalid type identity")
        layout_types.append(identity)
        _unsigned(layout["size_bytes"], f"{path}.size_bytes")
        alignment = _unsigned(
            layout["alignment"], f"{path}.alignment", positive=True
        )
        if alignment & (alignment - 1) or alignment > maximum_alignment:
            _fail(f"{path}.alignment", "unsupported alignment")
        if layout["endianness"] not in {
            "not-applicable", target["endianness"]
        }:
            _fail(f"{path}.endianness", "layout differs from target")
        if layout["representation"] not in {"semantic", "c", "packed"}:
            _fail(f"{path}.representation", "unsupported representation")
        requires_unsafe = layout["representation"] in {"c", "packed"}
        if layout["unsafe"] is not requires_unsafe:
            _fail(f"{path}.unsafe", "unsafe marker differs from layout")
        if requires_unsafe and value["profile"] not in {"systems", "freestanding"}:
            _fail(path, "physical layout is unavailable in this profile")
        has_unsafe_layout = has_unsafe_layout or requires_unsafe
    if layout_types != sorted(set(layout_types)):
        _fail("$.layouts", "layout types must be unique and sorted")

    operations = value["unsafe_operations"]
    if (
        not isinstance(operations, list)
        or operations != sorted(set(operations))
        or any(
            operation not in MEMORY_UNSAFE_OPERATIONS_0_3
            for operation in operations
        )
    ):
        _fail("$.unsafe_operations", "invalid unsafe operation set")
    if operations and value["profile"] not in {"systems", "freestanding"}:
        _fail("$.unsafe_operations", "unsafe operations unavailable in profile")
    if (
        any(region["unsafe"] for region in regions.values())
        or has_unsafe_loan
        or has_unsafe_layout
    ) and not operations:
        _fail(
            "$.unsafe_operations",
            "unsafe memory requires an explicit boundary",
        )

    unsigned = {
        key: member for key, member in value.items()
        if key != "memory_sha256"
    }
    if value["memory_sha256"] != canonical_hash(unsigned):
        _fail("$.memory_sha256", "memory model identity mismatch")
    return value


def build_memory_model_0_3(
    profile: str,
    target: dict[str, Any],
    regions: list[dict[str, Any]],
    loans: list[dict[str, Any]],
    layouts: list[dict[str, Any]],
    unsafe_operations: list[str],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.memory-model/0.3",
        "profile": profile,
        "target": target,
        "regions": regions,
        "loans": loans,
        "layouts": layouts,
        "unsafe_operations": unsafe_operations,
        "read_only": True,
    }
    return validate_memory_model_0_3(
        {**unsigned, "memory_sha256": canonical_hash(unsigned)}
    )
