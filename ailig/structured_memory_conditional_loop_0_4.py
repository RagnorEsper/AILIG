"""Conditional loops guarded by persistent temporal-memory invariants 0.4."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from ailig.memory_stateful_program_0_4 import (
    build_memory_stateful_program_0_4,
    build_memory_stateful_value_program_0_4,
    execute_memory_stateful_value_program_0_4,
)
from ailig.structured_conditional_loop_0_4 import (
    execute_structured_conditional_loop_plan_0_4,
    validate_structured_conditional_loop_plan_0_4,
)
from ailig.structured_memory_loop_invariant_0_4 import (
    prove_structured_memory_loop_invariant_0_4,
    validate_structured_memory_loop_invariant_plan_0_4,
)
from ailig.validator import (
    ValidationError,
    canonical_hash,
    validate_typed_module_interface,
    validate_typed_module_interface_0_3,
)


def _fail(path, message):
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


def validate_structured_memory_conditional_loop_plan_0_4(value: Any) -> dict[str, Any]:
    members = {"schema", "loop", "memory_invariant", "read_only", "plan_sha256"}
    if not isinstance(value, dict) or set(value) != members:
        _fail("$", "memory conditional loop plan members differ")
    if (
        value["schema"] != "ailig.structured-memory-conditional-loop-plan/0.4"
        or value["read_only"] is not True
    ):
        _fail("$.schema", "unsupported memory conditional loop plan")
    loop = validate_structured_conditional_loop_plan_0_4(value["loop"])
    invariant = validate_structured_memory_loop_invariant_plan_0_4(
        value["memory_invariant"]
    )
    if invariant["schedule"]["module"] != loop["module"]:
        _fail(
            "$.memory_invariant.schedule.module",
            "invariant must prove the executed loop module",
        )
    unsigned = {key: member for key, member in value.items() if key != "plan_sha256"}
    if value["plan_sha256"] != canonical_hash(unsigned):
        _fail("$.plan_sha256", "memory conditional loop identity mismatch")
    return value


def build_structured_memory_conditional_loop_plan_0_4(loop, memory_invariant):
    unsigned = {
        "schema": "ailig.structured-memory-conditional-loop-plan/0.4",
        "loop": loop,
        "memory_invariant": memory_invariant,
        "read_only": True,
    }
    return validate_structured_memory_conditional_loop_plan_0_4(
        {**unsigned, "plan_sha256": canonical_hash(unsigned)}
    )


def _execute_guarded_loop(plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    proof = prove_structured_memory_loop_invariant_0_4(plan["memory_invariant"])
    outcome = execute_structured_conditional_loop_plan_0_4(plan["loop"])
    return proof, outcome


def execute_structured_memory_conditional_loop_plan_0_4(value):
    plan = validate_structured_memory_conditional_loop_plan_0_4(value)
    proof, outcome = _execute_guarded_loop(plan)
    unsigned = {
        "schema": "ailig.structured-memory-conditional-loop-outcome/0.4",
        "plan_sha256": plan["plan_sha256"],
        "memory_proof_sha256": proof["proof_sha256"],
        "loop_execution_sha256": outcome["execution_sha256"],
        "status": outcome["status"],
        "fuel_consumed": outcome["fuel_consumed"],
        "final_result": outcome["final_result"],
        "memory_proof": proof,
        "loop_outcome": outcome,
        "read_only": True,
    }
    return {**unsigned, "execution_sha256": canonical_hash(unsigned)}


def validate_structured_memory_stateful_loop_plan_0_4(value: Any) -> dict[str, Any]:
    members = {
        "schema",
        "loop",
        "interface",
        "allocations",
        "accesses",
        "initial_regions",
        "write_operation_id",
        "read_only",
        "plan_sha256",
    }
    if not isinstance(value, dict) or set(value) != members:
        _fail("$", "stateful memory loop plan members differ")
    if (
        value["schema"] != "ailig.structured-memory-stateful-loop-plan/0.4"
        or value["read_only"] is not True
    ):
        _fail("$.schema", "unsupported stateful memory loop plan")
    loop = validate_structured_memory_conditional_loop_plan_0_4(value["loop"])
    _validate_interface(value["interface"])
    for key in ("allocations", "accesses", "initial_regions"):
        if not isinstance(value[key], list):
            _fail(f"$.{key}", "must be an array")
    operation_id = value["write_operation_id"]
    if not isinstance(operation_id, str) or not operation_id:
        _fail("$.write_operation_id", "must be a non-empty string")
    schedule = loop["memory_invariant"]["schedule"]
    step = loop["loop"]["step"]
    step_operations = [
        placement["operation"]
        for placement in schedule["placements"]
        if placement["function"] == step
    ]
    writes = [
        operation
        for operation in step_operations
        if operation.get("id") == operation_id and operation.get("op") == "memory.write"
    ]
    if len(writes) != 1:
        _fail(
            "$.write_operation_id",
            "must identify exactly one scheduled step memory.write",
        )
    access_ids = [item.get("operation_id") for item in value["accesses"]]
    if operation_id not in access_ids:
        _fail("$.accesses", "scheduled write requires a typed access")
    unsigned = {key: member for key, member in value.items() if key != "plan_sha256"}
    if value["plan_sha256"] != canonical_hash(unsigned):
        _fail("$.plan_sha256", "stateful memory loop identity mismatch")
    return value


def build_structured_memory_stateful_loop_plan_0_4(
    loop: dict[str, Any],
    interface: dict[str, Any],
    allocations: list[dict[str, Any]],
    accesses: list[dict[str, Any]],
    initial_regions: list[dict[str, Any]],
    write_operation_id: str,
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.structured-memory-stateful-loop-plan/0.4",
        "loop": loop,
        "interface": interface,
        "allocations": allocations,
        "accesses": accesses,
        "initial_regions": initial_regions,
        "write_operation_id": write_operation_id,
        "read_only": True,
    }
    return validate_structured_memory_stateful_loop_plan_0_4(
        {**unsigned, "plan_sha256": canonical_hash(unsigned)}
    )


def execute_structured_memory_stateful_loop_plan_0_4(value: Any) -> dict[str, Any]:
    plan = validate_structured_memory_stateful_loop_plan_0_4(value)
    guarded = plan["loop"]
    proof, loop_outcome = _execute_guarded_loop(guarded)
    schedule = guarded["memory_invariant"]["schedule"]
    current_state = deepcopy(guarded["memory_invariant"]["initial_state"])
    current_regions = deepcopy(plan["initial_regions"])
    step_name = guarded["loop"]["step"]
    operations = [
        deepcopy(placement["operation"])
        for placement in schedule["placements"]
        if placement["function"] == step_name
    ]
    operation_ids = {item["id"] for item in operations}
    accesses = [
        deepcopy(item)
        for item in plan["accesses"]
        if item.get("operation_id") in operation_ids
    ]
    write_access = next(
        item
        for item in accesses
        if item.get("operation_id") == plan["write_operation_id"]
    )
    iterations = []
    for check in loop_outcome["checks"]:
        if check["step_execution_sha256"] is None:
            continue
        result = check["result"]
        if result.get("type_sha256") != write_access.get("type_sha256"):
            _fail("$.write_operation_id", "step result type differs from memory write type")
        stateful = build_memory_stateful_program_0_4(
            schedule["memory"], current_state, operations
        )
        value_program = build_memory_stateful_value_program_0_4(
            stateful,
            plan["interface"],
            plan["allocations"],
            accesses,
            current_regions,
            [
                {
                    "operation_id": plan["write_operation_id"],
                    "value": result["value"],
                }
            ],
        )
        receipt = execute_memory_stateful_value_program_0_4(value_program)
        current_state = deepcopy(receipt["final_state"])
        current_regions = deepcopy(receipt["final_regions"])
        iterations.append(
            {
                "iteration": check["iteration"],
                "step_execution_sha256": check["step_execution_sha256"],
                "value_execution_sha256": receipt["execution_sha256"],
                "written_value": deepcopy(result),
            }
        )
    unsigned = {
        "schema": "ailig.structured-memory-stateful-loop-outcome/0.4",
        "plan_sha256": plan["plan_sha256"],
        "memory_proof_sha256": proof["proof_sha256"],
        "loop_execution_sha256": loop_outcome["execution_sha256"],
        "status": loop_outcome["status"],
        "fuel_consumed": loop_outcome["fuel_consumed"],
        "iterations": iterations,
        "final_result": loop_outcome["final_result"],
        "final_state": current_state,
        "final_regions": current_regions,
        "read_only": True,
    }
    return {**unsigned, "execution_sha256": canonical_hash(unsigned)}
