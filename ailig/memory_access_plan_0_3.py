"""Typed layout and bounds proof for AILIG temporal memory 0.3."""

from __future__ import annotations

from typing import Any

from ailig.memory_program_0_3 import validate_memory_program_0_3
from ailig.validator import (
    ValidationError,
    canonical_hash,
    validate_typed_module_interface,
    validate_typed_module_interface_0_3,
)


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _validate_interface(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail("$.interface", "typed module interface must be an object")
    schema = value.get("schema")
    if schema == "ailig.typed-module-interface/0.2":
        return validate_typed_module_interface(value)
    if schema == "ailig.typed-module-interface/0.3":
        return validate_typed_module_interface_0_3(value)
    _fail("$.interface.schema", "unsupported typed module interface")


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


def _unsigned(value: Any, path: str, *, positive: bool = False) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < int(positive)
        or value > 2**64 - 1
    ):
        _fail(path, "invalid unsigned integer")
    return value


def validate_memory_access_plan_0_3(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "interface",
        "program",
        "allocations",
        "accesses",
        "read_only",
        "plan_sha256",
    }:
        _fail("$", "memory access plan members differ")
    if (
        value["schema"] != "ailig.memory-access-plan/0.3"
        or value["read_only"] is not True
        or not isinstance(value["allocations"], list)
        or not isinstance(value["accesses"], list)
    ):
        _fail("$.schema", "unsupported memory access plan")
    interface = _validate_interface(value["interface"])
    program = validate_memory_program_0_3(value["program"])
    memory = program["memory"]
    if interface["profile"] != memory["profile"]:
        _fail("$.interface.profile", "interface and memory profiles differ")

    declared_types = {
        descriptor["type_sha256"] for descriptor in interface["types"]
    }
    layouts = {
        layout["type_sha256"]: layout for layout in memory["layouts"]
    }
    regions = {
        region["name"]: region for region in memory["regions"]
    }
    loans = {loan["name"]: loan for loan in memory["loans"]}
    created_regions = [
        operation["region"]
        for operation in program["operations"]
        if operation["op"] == "memory.create"
    ]

    capacities: dict[str, int] = {}
    allocation_names = []
    capabilities: dict[str, dict[str, Any]] = {}
    region_capabilities: dict[str, str] = {}
    allocator_for_region = {
        "implicit-stack": "stack",
        "static-image": "static",
        "capability": "heap",
        "external": "external",
    }
    for index, allocation in enumerate(value["allocations"]):
        path = f"$.allocations[{index}]"
        if (
            not isinstance(allocation, dict)
            or set(allocation) != {
                "region", "capacity_bytes", "capability"
            }
        ):
            _fail(path, "allocation members differ")
        region = _identifier(allocation["region"], f"{path}.region")
        if region not in regions:
            _fail(f"{path}.region", "unknown region")
        allocation_names.append(region)
        capacity = _unsigned(
            allocation["capacity_bytes"],
            f"{path}.capacity_bytes",
            positive=True,
        )
        capacities[region] = capacity
        capability = allocation["capability"]
        if not isinstance(capability, dict) or set(capability) != {
            "id", "allocator", "max_allocations", "max_bytes", "alignment"
        }:
            _fail(f"{path}.capability", "capability members differ")
        capability_id = _identifier(
            capability["id"], f"{path}.capability.id"
        )
        expected_allocator = allocator_for_region[regions[region]["allocation"]]
        if capability["allocator"] != expected_allocator:
            _fail(
                f"{path}.capability.allocator",
                "allocator differs from region policy",
            )
        maximum_allocations = _unsigned(
            capability["max_allocations"],
            f"{path}.capability.max_allocations",
            positive=True,
        )
        maximum_bytes = _unsigned(
            capability["max_bytes"],
            f"{path}.capability.max_bytes",
            positive=True,
        )
        alignment = _unsigned(
            capability["alignment"],
            f"{path}.capability.alignment",
            positive=True,
        )
        if maximum_allocations < 1 or maximum_bytes < capacity:
            _fail(f"{path}.capability", "allocation exceeds capability budget")
        if (
            alignment & (alignment - 1)
            or alignment > memory["target"]["maximum_alignment"]
        ):
            _fail(
                f"{path}.capability.alignment",
                "unsupported capability alignment",
            )
        definition = {
            "allocator": capability["allocator"],
            "max_allocations": maximum_allocations,
            "max_bytes": maximum_bytes,
            "alignment": alignment,
        }
        if (
            capability_id in capabilities
            and capabilities[capability_id] != definition
        ):
            _fail(
                f"{path}.capability",
                "shared capability definition differs",
            )
        capabilities[capability_id] = definition
        region_capabilities[region] = capability_id
    if allocation_names != sorted(set(allocation_names)):
        _fail("$.allocations", "allocations must be unique and sorted")
    live_usage = {
        capability_id: {"allocations": 0, "bytes": 0}
        for capability_id in capabilities
    }
    live_regions = set()
    for operation in program["operations"]:
        if operation["op"] == "memory.create":
            region = operation["region"]
            capability_id = region_capabilities[region]
            usage = live_usage[capability_id]
            usage["allocations"] += 1
            usage["bytes"] += capacities[region]
            live_regions.add(region)
            capability = capabilities[capability_id]
            if (
                usage["allocations"] > capability["max_allocations"]
                or usage["bytes"] > capability["max_bytes"]
            ):
                _fail(
                    "$.allocations",
                    f"live capability {capability_id} budget exceeded",
                )
        elif operation["op"] == "memory.release-region":
            region = operation["region"]
            if region not in live_regions:
                _fail("$.program.operations", "capability release is not live")
            capability_id = region_capabilities[region]
            usage = live_usage[capability_id]
            usage["allocations"] -= 1
            usage["bytes"] -= capacities[region]
            live_regions.remove(region)
    if set(allocation_names) != set(created_regions):
        _fail(
            "$.allocations",
            "allocations must cover exactly the created regions",
        )

    expected_operations = [
        operation
        for operation in program["operations"]
        if operation["op"] in {"memory.read", "memory.write"}
    ]
    if len(value["accesses"]) != len(expected_operations):
        _fail("$.accesses", "accesses must cover every memory access")
    access_ids = []
    for index, (access, operation) in enumerate(
        zip(value["accesses"], expected_operations, strict=True)
    ):
        path = f"$.accesses[{index}]"
        if not isinstance(access, dict) or set(access) != {
            "operation_id",
            "kind",
            "loan",
            "type_sha256",
            "offset_bytes",
        }:
            _fail(path, "access members differ")
        operation_id = _identifier(
            access["operation_id"], f"{path}.operation_id"
        )
        access_ids.append(operation_id)
        kind = access["kind"]
        expected_kind = operation["op"].removeprefix("memory.")
        if operation_id != operation["id"] or kind != expected_kind:
            _fail(path, "access differs from temporal operation")
        loan_name = access["loan"]
        if loan_name != operation["loan"] or loan_name not in loans:
            _fail(f"{path}.loan", "access loan differs from operation")
        identity = access["type_sha256"]
        if identity not in declared_types:
            _fail(f"{path}.type_sha256", "type is not declared")
        if identity not in layouts:
            _fail(f"{path}.type_sha256", "type has no memory layout")
        offset = _unsigned(access["offset_bytes"], f"{path}.offset_bytes")
        layout = layouts[identity]
        alignment = layout["alignment"]
        if offset % alignment:
            _fail(f"{path}.offset_bytes", "access is misaligned")
        region = loans[loan_name]["region"]
        capacity = capacities[region]
        size = layout["size_bytes"]
        if offset > capacity or size > capacity - offset:
            _fail(f"{path}.offset_bytes", "access exceeds region bounds")
    if len(access_ids) != len(set(access_ids)):
        _fail("$.accesses", "access operation identities must be unique")

    unsigned = {
        key: member for key, member in value.items() if key != "plan_sha256"
    }
    if value["plan_sha256"] != canonical_hash(unsigned):
        _fail("$.plan_sha256", "memory access plan identity mismatch")
    return value


def build_memory_access_plan_0_3(
    interface: dict[str, Any],
    program: dict[str, Any],
    allocations: list[dict[str, Any]],
    accesses: list[dict[str, Any]],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.memory-access-plan/0.3",
        "interface": interface,
        "program": program,
        "allocations": allocations,
        "accesses": accesses,
        "read_only": True,
    }
    return validate_memory_access_plan_0_3(
        {**unsigned, "plan_sha256": canonical_hash(unsigned)}
    )