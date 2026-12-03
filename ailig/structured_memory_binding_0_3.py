"""Fail-closed bridge between structured CIR and temporal typed memory."""

from __future__ import annotations

from typing import Any

from ailig.memory_access_plan_0_3 import validate_memory_access_plan_0_3
from ailig.structured_linked_module_0_3 import (
    validate_structured_linked_module_0_3,
)
from ailig.validator import ValidationError, canonical_hash


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _identifier(value: Any, path: str) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 96
        or value[0] not in "abcdefghijklmnopqrstuvwxyz"
        or any(
            character not in "abcdefghijklmnopqrstuvwxyz0123456789._-"
            for character in value
        )
    ):
        _fail(path, "invalid identifier")
    return value


def validate_structured_memory_binding_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "module",
        "access_plan",
        "placements",
        "read_only",
        "binding_sha256",
    }:
        _fail("$", "structured memory binding members differ")
    if (
        value["schema"] != "ailig.structured-memory-binding/0.3"
        or value["read_only"] is not True
        or not isinstance(value["placements"], list)
    ):
        _fail("$.schema", "unsupported structured memory binding")
    module = validate_structured_linked_module_0_3(value["module"])
    from ailig.indirect_call_0_4 import contains as contains_tables
    if contains_tables(module): _fail("$.module", "indirect tables have no temporal memory lowering")
    from ailig.recursive_graph_0_4 import contains
    if contains(module["interface"]["types"]): _fail("$.module", "recursive graphs have no temporal memory lowering")
    plan = validate_memory_access_plan_0_3(value["access_plan"])
    if module["interface"] != plan["interface"]:
        _fail("$.access_plan.interface", "module and memory interfaces differ")
    bodies = {body["function"]: body for body in module["bodies"]}
    operations = plan["program"]["operations"]
    if len(value["placements"]) != len(operations):
        _fail("$.placements", "placements must cover every temporal operation")
    anchor: tuple[str, str] | None = None
    identities: list[str] = []
    for index, (placement, operation) in enumerate(
        zip(value["placements"], operations, strict=True)
    ):
        path = f"$.placements[{index}]"
        if not isinstance(placement, dict) or set(placement) != {
            "operation_id",
            "function",
            "block",
            "position",
        }:
            _fail(path, "placement members differ")
        identity = _identifier(
            placement["operation_id"], f"{path}.operation_id"
        )
        function = _identifier(placement["function"], f"{path}.function")
        block = _identifier(placement["block"], f"{path}.block")
        position = placement["position"]
        if identity != operation["id"] or position != index:
            _fail(path, "placement differs from temporal program order")
        if function not in bodies:
            _fail(f"{path}.function", "function body is absent")
        if block not in {
            candidate["name"] for candidate in bodies[function]["blocks"]
        }:
            _fail(f"{path}.block", "block is absent")
        current = (function, block)
        if anchor is None:
            anchor = current
        elif anchor != current:
            _fail(
                path,
                "linear temporal program must use one structured block",
            )
        identities.append(identity)
    if len(identities) != len(set(identities)):
        _fail("$.placements", "operation identities must be unique")
    if anchor is None:
        _fail("$.placements", "must not be empty")
    function, block = anchor
    if bodies[function]["entry_block"] != block:
        _fail("$.placements", "memory schedule must anchor at the entry block")
    unsigned = {
        key: member
        for key, member in value.items()
        if key != "binding_sha256"
    }
    if value["binding_sha256"] != canonical_hash(unsigned):
        _fail("$.binding_sha256", "structured memory binding identity mismatch")
    return value


def build_structured_memory_binding_0_3(
    module: dict[str, Any],
    access_plan: dict[str, Any],
    function: str,
    block: str,
) -> dict[str, Any]:
    placements = [
        {
            "operation_id": operation["id"],
            "function": function,
            "block": block,
            "position": position,
        }
        for position, operation in enumerate(
            access_plan["program"]["operations"]
        )
    ]
    unsigned = {
        "schema": "ailig.structured-memory-binding/0.3",
        "module": module,
        "access_plan": access_plan,
        "placements": placements,
        "read_only": True,
    }
    return validate_structured_memory_binding_0_3(
        {**unsigned, "binding_sha256": canonical_hash(unsigned)}
    )
