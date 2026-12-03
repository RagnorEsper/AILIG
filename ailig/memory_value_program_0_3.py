"""Deterministic value execution over typed AILIG memory."""

from __future__ import annotations

from typing import Any

from ailig.memory_access_plan_0_3 import validate_memory_access_plan_0_3
from ailig.validator import ValidationError, canonical_hash
from ailig import float_bounded_0_4 as float_ext
from ailig.char_semantics_0_3 import char_to_u32_0_3, is_unicode_scalar_0_3
from ailig.typed_function_body_0_3 import INTEGER_BOUNDS


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _node_layout(node: dict[str, Any], path: str) -> tuple[int, int, list[tuple[str, dict[str, Any], int]]]:
    if node.get("kind") == "primitive" and node.get("name") in {
        "bool", "char", "f32", "f64", *INTEGER_BOUNDS
    }:
        name = node['name']
        size = 1 if name == 'bool' else 4 if name == 'char' else int(name[1:]) // 8
        return size, size, []
    if node.get("kind") == "array":
        element_size, element_alignment, _ = _node_layout(
            node["element"], f"{path}.element"
        )
        return element_size * node["length"], element_alignment, []
    if node.get("kind") != "record":
        _fail(
            path,
            "value execution supports primitives, arrays and semantic records",
        )
    offset = 0
    alignment = 1
    fields = []
    for field in node["fields"]:
        size, field_alignment, _ = _node_layout(field["type"], path)
        offset = (offset + field_alignment - 1) // field_alignment * field_alignment
        fields.append((field["name"], field["type"], offset))
        offset += size
        alignment = max(alignment, field_alignment)
    size = (offset + alignment - 1) // alignment * alignment
    return size, alignment, fields


def _value_type(
    plan: dict[str, Any], identity: str, path: str
) -> tuple[dict[str, Any], int, str]:
    descriptor = next(
        item for item in plan["interface"]["types"]
        if item["type_sha256"] == identity
    )
    node = descriptor["type"]
    size, alignment, _ = _node_layout(node, path)
    layout = next(
        item for item in plan["program"]["memory"]["layouts"]
        if item["type_sha256"] == identity
    )
    if (
        layout["size_bytes"] != size
        or layout["alignment"] != alignment
        or layout["representation"] != "semantic"
    ):
        _fail(path, "semantic layout differs from value type")
    return node, size, layout["endianness"]


def _encode(node: dict[str, Any], size: int, endianness: str, value: Any, path: str) -> bytes:
    name = node.get("name")
    if node['kind'] == 'primitive' and name in ('f32', 'f64'):
        float_ext.validate_value(value, node, path)
        return int(value['bits'], 16).to_bytes(size, endianness)
    if node['kind'] == 'primitive' and name == 'char':
        return char_to_u32_0_3(value, path).to_bytes(4, endianness)
    if node["kind"] == "primitive" and name == "bool":
        if not isinstance(value, bool):
            _fail(path, "bool value required")
        return bytes([int(value)])
    if node["kind"] == "primitive" and (
        isinstance(value, bool) or not isinstance(value, int)
    ):
        _fail(path, "integer value required")
    if node["kind"] == "primitive":
        lower, upper = INTEGER_BOUNDS[name]
        if not lower <= value <= upper:
            _fail(path, "integer value exceeds declared width")
        return value.to_bytes(size, endianness, signed=name.startswith('i'))
    if node["kind"] == "array":
        length = node["length"]
        if not isinstance(value, list) or len(value) != length:
            _fail(path, "array value length differs")
        element = node["element"]
        element_size = _node_layout(element, f"{path}.element")[0]
        encoded = bytearray(size)
        for index, item in enumerate(value):
            offset = index * element_size
            encoded[offset:offset + element_size] = _encode(
                element,
                element_size,
                endianness,
                item,
                f"{path}[{index}]",
            )
        return bytes(encoded)
    fields = _node_layout(node, path)[2]
    if not isinstance(value, dict) or set(value) != {
        field[0] for field in fields
    }:
        _fail(path, "record value members differ")
    encoded = bytearray(size)
    for field_name, field_type, offset in fields:
        field_size = _node_layout(field_type, path)[0]
        encoded[offset:offset + field_size] = _encode(
            field_type, field_size, endianness,
            value[field_name], f"{path}.{field_name}",
        )
    return bytes(encoded)


def _decode(node: dict[str, Any], data: bytes, endianness: str, path: str) -> Any:
    name = node.get("name")
    if node['kind'] == 'primitive' and name in ('f32', 'f64'):
        value = {'bits': f'{int.from_bytes(data, endianness):0{len(data)*2}x}'}
        float_ext.validate_value(value, node, path)
        return value
    if node['kind'] == 'primitive' and name == 'char':
        value = int.from_bytes(data, endianness)
        if not is_unicode_scalar_0_3(value):
            _fail(path, 'stored char is not a Unicode scalar')
        return chr(value)
    if node["kind"] == "primitive" and name == "bool":
        if data not in {b"\x00", b"\x01"}:
            _fail(path, "stored bool has invalid representation")
        return data == b"\x01"
    if node["kind"] == "primitive":
        return int.from_bytes(data, endianness, signed=name.startswith('i'))
    if node["kind"] == "array":
        element = node["element"]
        element_size = _node_layout(element, f"{path}.element")[0]
        return [
            _decode(
                element,
                data[index * element_size:(index + 1) * element_size],
                endianness,
                f"{path}[{index}]",
            )
            for index in range(node["length"])
        ]
    result = {}
    occupied = set()
    for field_name, field_type, offset in _node_layout(node, path)[2]:
        field_size = _node_layout(field_type, path)[0]
        occupied.update(range(offset, offset + field_size))
        result[field_name] = _decode(
            field_type, data[offset:offset + field_size],
            endianness, f"{path}.{field_name}",
        )
    if any(byte != 0 for index, byte in enumerate(data) if index not in occupied):
        _fail(path, "record padding must be zero")
    return result


def validate_memory_value_program_0_3(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "access_plan", "initial_regions", "writes", "read_only",
        "value_program_sha256",
    }:
        _fail("$", "memory value program members differ")
    if (
        value["schema"] != "ailig.memory-value-program/0.3"
        or value["read_only"] is not True
        or not isinstance(value["initial_regions"], list)
        or not isinstance(value["writes"], list)
    ):
        _fail("$.schema", "unsupported memory value program")
    plan = validate_memory_access_plan_0_3(value["access_plan"])
    capacities = {
        item["region"]: item["capacity_bytes"]
        for item in plan["allocations"]
    }
    region_names = []
    for index, initial in enumerate(value["initial_regions"]):
        path = f"$.initial_regions[{index}]"
        if not isinstance(initial, dict) or set(initial) != {
            "region", "bytes_hex"
        }:
            _fail(path, "initial region members differ")
        region = initial["region"]
        encoded = initial["bytes_hex"]
        if region not in capacities:
            _fail(f"{path}.region", "unknown allocation")
        if (
            not isinstance(encoded, str)
            or len(encoded) != capacities[region] * 2
            or any(character not in "0123456789abcdef" for character in encoded)
        ):
            _fail(f"{path}.bytes_hex", "initial bytes differ from capacity")
        region_names.append(region)
    if region_names != sorted(capacities):
        _fail(
            "$.initial_regions",
            "initial regions must cover allocations in canonical order",
        )
    access_by_id = {
        access["operation_id"]: access for access in plan["accesses"]
    }
    expected = [
        operation["id"] for operation in plan["program"]["operations"]
        if operation["op"] == "memory.write"
    ]
    identities = []
    for index, write in enumerate(value["writes"]):
        path = f"$.writes[{index}]"
        if not isinstance(write, dict) or set(write) != {
            "operation_id", "value"
        }:
            _fail(path, "write value members differ")
        identity = write["operation_id"]
        if identity not in access_by_id:
            _fail(f"{path}.operation_id", "unknown write access")
        access = access_by_id[identity]
        if access["kind"] != "write":
            _fail(f"{path}.operation_id", "access is not a write")
        node, size, endianness = _value_type(
            plan, access["type_sha256"], f"{path}.value"
        )
        _encode(node, size, endianness, write["value"], f"{path}.value")
        identities.append(identity)
    if identities != expected:
        _fail("$.writes", "writes must cover temporal writes in program order")
    unsigned = {
        key: member for key, member in value.items()
        if key != "value_program_sha256"
    }
    if value["value_program_sha256"] != canonical_hash(unsigned):
        _fail("$.value_program_sha256", "memory value program identity mismatch")
    return value


def build_memory_value_program_0_3(
    access_plan: dict[str, Any],
    initial_regions: list[dict[str, Any]],
    writes: list[dict[str, Any]],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.memory-value-program/0.3",
        "access_plan": access_plan,
        "initial_regions": initial_regions,
        "writes": writes,
        "read_only": True,
    }
    return validate_memory_value_program_0_3(
        {
            **unsigned,
            "value_program_sha256": canonical_hash(unsigned),
        }
    )


def execute_memory_value_program_0_3(
    value: dict[str, Any],
) -> dict[str, Any]:
    program = validate_memory_value_program_0_3(value)
    plan = program["access_plan"]
    templates = {
        item["region"]: bytearray.fromhex(item["bytes_hex"])
        for item in program["initial_regions"]
    }
    storage: dict[str, bytearray] = {}
    retired: dict[str, bytearray] = {}
    loans = {
        loan["name"]: loan["region"]
        for loan in plan["program"]["memory"]["loans"]
    }
    accesses = {
        access["operation_id"]: access for access in plan["accesses"]
    }
    writes = {
        item["operation_id"]: item["value"] for item in program["writes"]
    }
    allocations = {
        item["region"]: item for item in plan["allocations"]
    }
    live_usage: dict[str, list[int]] = {}
    capability_events = []
    reads = []
    for operation in plan["program"]["operations"]:
        if operation["op"] in {"memory.create", "memory.release-region"}:
            region = operation["region"]
            allocation = allocations[region]
            capability = allocation["capability"]
            usage = live_usage.setdefault(capability["id"], [0, 0])
            if operation["op"] == "memory.create":
                if region in storage:
                    _fail("$.operations", "allocator region is already live")
                storage[region] = bytearray(templates[region])
                retired.pop(region, None)
                usage[0] += 1
                usage[1] += allocation["capacity_bytes"]
            else:
                if region not in storage:
                    _fail("$.operations", "allocator region is not live")
                retired[region] = storage.pop(region)
                usage[0] -= 1
                usage[1] -= allocation["capacity_bytes"]
            capability_events.append(
                {
                    "operation_id": operation["id"],
                    "capability_id": capability["id"],
                    "allocator": capability["allocator"],
                    "region": region,
                    "action": (
                        "acquired"
                        if operation["op"] == "memory.create"
                        else "revoked"
                    ),
                    "capacity_bytes": allocation["capacity_bytes"],
                    "live_allocations": usage[0],
                    "live_bytes": usage[1],
                }
            )
        if operation["op"] not in {"memory.read", "memory.write"}:
            continue
        access = accesses[operation["id"]]
        node, size, endianness = _value_type(
            plan, access["type_sha256"], "$.access_plan"
        )
        region = loans[access["loan"]]
        if region not in storage:
            _fail("$.operations", "physical access targets inactive region")
        offset = access["offset_bytes"]
        if access["kind"] == "write":
            storage[region][offset:offset + size] = _encode(
                node, size, endianness, writes[operation["id"]], "$.writes"
            )
        else:
            reads.append(
                {
                    "operation_id": operation["id"],
                    "type_sha256": access["type_sha256"],
                    "value": _decode(
                        node,
                        bytes(storage[region][offset:offset + size]),
                        endianness,
                        "$.reads",
                    ),
                }
            )
    snapshots = {**retired, **storage}
    unsigned = {
        "schema": "ailig.memory-value-execution-receipt/0.3",
        "value_program_sha256": program["value_program_sha256"],
        "capability_events": capability_events,
        "reads": reads,
        "final_regions": [
            {"region": region, "bytes_hex": snapshots[region].hex()}
            for region in sorted(snapshots)
        ],
        "read_only": True,
    }
    return {**unsigned, "execution_sha256": canonical_hash(unsigned)}
