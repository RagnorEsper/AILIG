"""Deterministic typed counted loops over an acyclic structured step 0.4."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.validator import ValidationError, canonical_hash


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def validate_structured_counted_loop_plan_0_4(value: Any) -> dict[str, Any]:
    members = {"schema", "module", "step", "arguments", "state_index", "iterations", "max_iterations", "limits", "read_only", "plan_sha256"}
    if not isinstance(value, dict) or set(value) != members: _fail("$", "counted loop plan members differ")
    if value["schema"] != "ailig.structured-counted-loop-plan/0.4" or value["read_only"] is not True: _fail("$.schema", "unsupported counted loop plan")
    module = validate_structured_linked_module_0_3(value["module"]); validate_structured_linked_execution_limits_0_3(value["limits"])
    if value["step"] not in module["entrypoints"]: _fail("$.step", "step is not an exported entrypoint")
    if not isinstance(value["arguments"], list) or not value["arguments"]: _fail("$.arguments", "must be a non-empty array")
    for member in ("state_index", "iterations", "max_iterations"):
        if isinstance(value[member], bool) or not isinstance(value[member], int) or not 0 <= value[member] <= 0xFFFFFFFF: _fail(f"$.{member}", "must be a u32")
    if value["state_index"] >= len(value["arguments"]): _fail("$.state_index", "state argument is absent")
    if not 1 <= value["max_iterations"] <= 65_536 or value["iterations"] > value["max_iterations"]: _fail("$.iterations", "iteration fuel is invalid")
    body = next(body for body in module["bodies"] if body["function"] == value["step"]); entry = next(block for block in body["blocks"] if block["name"] == body["entry_block"])
    if len(entry["parameters"]) != len(value["arguments"]): _fail("$.arguments", "argument arity differs from step")
    state_type = entry["parameters"][value["state_index"]]["type_sha256"]
    if value["arguments"][value["state_index"]].get("type_sha256") != state_type: _fail("$.arguments", "state argument type differs from step")
    declarations = {item["name"]: item for item in module["interface"]["functions"]}; descriptors = {item["type_sha256"]: item["type"] for item in module["interface"]["types"]}; signature = descriptors[declarations[value["step"]]["type_sha256"]]; result_type = next(identity for identity, descriptor in descriptors.items() if descriptor == signature["result"])
    if result_type != state_type: _fail("$.step", "step result must preserve state type")
    unsigned = {key: member for key, member in value.items() if key != "plan_sha256"}
    if value["plan_sha256"] != canonical_hash(unsigned): _fail("$.plan_sha256", "counted loop plan identity mismatch")
    return value


def build_structured_counted_loop_plan_0_4(module: Any, step: str, arguments: list[dict[str, Any]], state_index: int, iterations: int, max_iterations: int, limits: Any) -> dict[str, Any]:
    unsigned = {"schema": "ailig.structured-counted-loop-plan/0.4", "module": module, "step": step, "arguments": arguments, "state_index": state_index, "iterations": iterations, "max_iterations": max_iterations, "limits": limits, "read_only": True}
    return validate_structured_counted_loop_plan_0_4({**unsigned, "plan_sha256": canonical_hash(unsigned)})


def execute_structured_counted_loop_plan_0_4(value: Any) -> dict[str, Any]:
    plan = validate_structured_counted_loop_plan_0_4(value); arguments = deepcopy(plan["arguments"]); executions = []
    for iteration in range(plan["iterations"]):
        input_sha256 = canonical_hash(arguments); receipt = execute_structured_linked_module_0_3(plan["module"], plan["step"], arguments, plan["limits"]); arguments[plan["state_index"]] = deepcopy(receipt["result"]); executions.append({"iteration": iteration, "input_sha256": input_sha256, "execution_sha256": receipt["execution_sha256"], "result": receipt["result"]})
    unsigned = {"schema": "ailig.structured-counted-loop-receipt/0.4", "plan_sha256": plan["plan_sha256"], "fuel_consumed": plan["iterations"], "fuel_remaining": plan["max_iterations"] - plan["iterations"], "executions": executions, "final_arguments": arguments, "final_result": arguments[plan["state_index"]], "read_only": True}
    return {**unsigned, "execution_sha256": canonical_hash(unsigned)}
