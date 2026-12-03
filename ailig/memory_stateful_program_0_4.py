"""Temporal memory execution from an explicit persistent state 0.4."""
from __future__ import annotations

from typing import Any

from ailig.memory_access_plan_0_3 import build_memory_access_plan_0_3
from ailig.memory_model_0_3 import validate_memory_model_0_3
from ailig.memory_program_0_3 import MEMORY_TEMPORAL_OPERATIONS_0_3, build_memory_program_0_3
from ailig.memory_value_program_0_3 import (
    build_memory_value_program_0_3,
    execute_memory_value_program_0_3,
)
from ailig.structured_memory_join_0_4 import _apply, _initial_state, _state_receipt
from ailig.validator import (
    ValidationError,
    canonical_hash,
    validate_typed_module_interface,
    validate_typed_module_interface_0_3,
)


INTERNAL_STATEFUL_ID_PREFIX = "ailig.internal.stateful."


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


def _identifier(
    value: Any,
    path: str,
    *,
    reject_internal: bool = False,
) -> str:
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
    if reject_internal and value.startswith(INTERNAL_STATEFUL_ID_PREFIX):
        _fail(path, "reserved stateful internal identifier")
    return value


def _synthetic_id(kind: str, name: str) -> str:
    return f"{INTERNAL_STATEFUL_ID_PREFIX}{kind}.{canonical_hash(name)}"


def validate_memory_stateful_program_0_4(value: Any) -> dict[str, Any]:
    members = {
        "schema",
        "memory",
        "initial_state",
        "operations",
        "read_only",
        "program_sha256",
    }
    if not isinstance(value, dict) or set(value) != members:
        _fail("$", "stateful memory program members differ")
    if (
        value["schema"] != "ailig.memory-stateful-program/0.4"
        or value["read_only"] is not True
        or not isinstance(value["operations"], list)
        or not value["operations"]
        or len(value["operations"]) > 100000
    ):
        _fail("$.schema", "unsupported stateful memory program")
    memory = validate_memory_model_0_3(value["memory"])
    _initial_state(memory, value["initial_state"])
    identities = []
    for index, operation in enumerate(value["operations"]):
        path = f"$.operations[{index}]"
        opcode = operation.get("op") if isinstance(operation, dict) else None
        reference = (
            "region"
            if opcode in {"memory.create", "memory.release-region"}
            else "loan"
        )
        if (
            opcode not in MEMORY_TEMPORAL_OPERATIONS_0_3
            or set(operation) != {"id", "op", reference}
        ):
            _fail(path, "invalid temporal operation")
        identities.append(
            _identifier(
                operation["id"],
                f"{path}.id",
                reject_internal=True,
            )
        )
        _identifier(operation[reference], f"{path}.{reference}")
    if len(identities) != len(set(identities)):
        _fail("$.operations", "operation identities must be unique")
    unsigned = {
        key: member for key, member in value.items() if key != "program_sha256"
    }
    if value["program_sha256"] != canonical_hash(unsigned):
        _fail("$.program_sha256", "stateful memory program identity mismatch")
    return value


def build_memory_stateful_program_0_4(memory, initial_state, operations):
    unsigned = {
        "schema": "ailig.memory-stateful-program/0.4",
        "memory": memory,
        "initial_state": initial_state,
        "operations": operations,
        "read_only": True,
    }
    return validate_memory_stateful_program_0_4(
        {**unsigned, "program_sha256": canonical_hash(unsigned)}
    )


def execute_memory_stateful_program_0_4(value):
    program = validate_memory_stateful_program_0_4(value)
    state = _initial_state(program["memory"], program["initial_state"])
    reads = writes = 0
    trace = []
    for index, operation in enumerate(program["operations"]):
        _apply(program["memory"], state, operation, f"$.operations[{index}]")
        trace.append(operation["id"])
        reads += operation["op"] == "memory.read"
        writes += operation["op"] == "memory.write"
    unsigned = {
        "schema": "ailig.memory-stateful-execution-receipt/0.4",
        "program_sha256": program["program_sha256"],
        "trace": trace,
        "reads": reads,
        "writes": writes,
        "initial_state": program["initial_state"],
        "final_state": _state_receipt(state),
        "read_only": True,
    }
    return {**unsigned, "execution_sha256": canonical_hash(unsigned)}


def validate_memory_stateful_value_program_0_4(value: Any) -> dict[str, Any]:
    members = {
        "schema",
        "stateful_program",
        "interface",
        "allocations",
        "accesses",
        "initial_regions",
        "writes",
        "read_only",
        "value_program_sha256",
    }
    if not isinstance(value, dict) or set(value) != members:
        _fail("$", "stateful value program members differ")
    if (
        value["schema"] != "ailig.memory-stateful-value-program/0.4"
        or value["read_only"] is not True
    ):
        _fail("$.schema", "unsupported stateful value program")
    validate_memory_stateful_program_0_4(value["stateful_program"])
    _validate_interface(value["interface"])
    templates = {
        "allocations": (
            {"region", "capacity_bytes", "capability"},
            "region",
            False,
        ),
        "accesses": (
            {"operation_id", "kind", "loan", "type_sha256", "offset_bytes"},
            "operation_id",
            True,
        ),
        "initial_regions": ({"region", "bytes_hex"}, "region", False),
        "writes": ({"operation_id", "value"}, "operation_id", True),
    }
    for key, (members, identity_key, reject_internal) in templates.items():
        items = value[key]
        if not isinstance(items, list):
            _fail(f"$.{key}", "must be an array")
        identities = []
        for index, item in enumerate(items):
            path = f"$.{key}[{index}]"
            if not isinstance(item, dict) or set(item) != members:
                _fail(path, "template members differ")
            identities.append(
                _identifier(
                    item[identity_key],
                    f"{path}.{identity_key}",
                    reject_internal=reject_internal,
                )
            )
        if len(identities) != len(set(identities)):
            _fail(f"$.{key}", "template identities must be unique")
    unsigned = {
        key: member for key, member in value.items()
        if key != "value_program_sha256"
    }
    if value["value_program_sha256"] != canonical_hash(unsigned):
        _fail("$.value_program_sha256", "stateful value program identity mismatch")
    return value


def build_memory_stateful_value_program_0_4(
    stateful_program: dict[str, Any],
    interface: dict[str, Any],
    allocations: list[dict[str, Any]],
    accesses: list[dict[str, Any]],
    initial_regions: list[dict[str, Any]],
    writes: list[dict[str, Any]],
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.memory-stateful-value-program/0.4",
        "stateful_program": stateful_program,
        "interface": interface,
        "allocations": allocations,
        "accesses": accesses,
        "initial_regions": initial_regions,
        "writes": writes,
        "read_only": True,
    }
    return validate_memory_stateful_value_program_0_4(
        {**unsigned, "value_program_sha256": canonical_hash(unsigned)}
    )


def execute_memory_stateful_value_program_0_4(value: Any) -> dict[str, Any]:
    program = validate_memory_stateful_value_program_0_4(value)
    stateful = program["stateful_program"]
    temporal = execute_memory_stateful_program_0_4(stateful)

    alive_regions = [
        item["name"]
        for item in stateful["initial_state"]["regions"]
        if item["state"] == "alive"
    ]
    active_loans = [
        item["name"]
        for item in stateful["initial_state"]["loans"]
        if item["state"] == "active"
    ]
    seeded_operations = [
        {
            "id": _synthetic_id("sr", region),
            "op": "memory.create",
            "region": region,
        }
        for region in alive_regions
    ] + [
        {
            "id": _synthetic_id("sl", loan),
            "op": "memory.borrow",
            "loan": loan,
        }
        for loan in active_loans
    ]
    final_active_loans = [
        item["name"]
        for item in temporal["final_state"]["loans"]
        if item["state"] == "active"
    ]
    releasable_regions = {
        item["name"]
        for item in stateful["memory"]["regions"]
        if item["lifetime"] in {"lexical", "dynamic"}
    }
    final_alive_regions = [
        item["name"]
        for item in temporal["final_state"]["regions"]
        if item["state"] == "alive" and item["name"] in releasable_regions
    ]
    closing_operations = [
        {
            "id": _synthetic_id("ul", loan),
            "op": "memory.release-loan",
            "loan": loan,
        }
        for loan in final_active_loans
    ] + [
        {
            "id": _synthetic_id("ur", region),
            "op": "memory.release-region",
            "region": region,
        }
        for region in final_alive_regions
    ]
    physical_operations = [
        *seeded_operations,
        *stateful["operations"],
        *closing_operations,
    ]
    physical_program = build_memory_program_0_3(
        stateful["memory"], physical_operations
    )
    access_plan = build_memory_access_plan_0_3(
        program["interface"],
        physical_program,
        program["allocations"],
        program["accesses"],
    )
    value_program = build_memory_value_program_0_3(
        access_plan,
        program["initial_regions"],
        program["writes"],
    )
    physical = execute_memory_value_program_0_3(value_program)
    unsigned = {
        "schema": "ailig.memory-stateful-value-execution-receipt/0.4",
        "value_program_sha256": program["value_program_sha256"],
        "temporal_execution_sha256": temporal["execution_sha256"],
        "physical_execution_sha256": physical["execution_sha256"],
        "initial_state": temporal["initial_state"],
        "final_state": temporal["final_state"],
        "reads": physical["reads"],
        "capability_events": physical["capability_events"],
        "final_regions": physical["final_regions"],
        "read_only": True,
    }
    return {**unsigned, "execution_sha256": canonical_hash(unsigned)}