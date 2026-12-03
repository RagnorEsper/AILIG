"""Fixed-point binding between structured SSA and physical memory 0.4."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from ailig.structured_linked_executor_0_3 import execute_structured_linked_module_0_3
from ailig.structured_memory_schedule_0_4 import select_structured_memory_operations_0_4
from ailig.structured_memory_unified_0_4 import (
    build_structured_memory_unified_plan_0_4,
    execute_structured_memory_unified_plan_0_4,
    validate_structured_memory_unified_plan_0_4,
)
from ailig.validator import ValidationError, canonical_hash


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def _module_indexes(plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    module = plan["unified_plan"]["schedule"]["module"]
    bodies = {body["function"]: body for body in module["bodies"]}
    types = {item["type_sha256"]: item["type"] for item in module["interface"]["types"]}
    return bodies, types


def validate_structured_memory_ssa_plan_0_4(value: Any) -> dict[str, Any]:
    members = {"schema", "unified_plan", "read_targets", "write_sources", "max_iterations", "read_only", "plan_sha256"}
    if not isinstance(value, dict) or set(value) != members:
        _fail("$", "SSA memory plan members differ")
    if value["schema"] != "ailig.structured-memory-ssa-plan/0.4" or value["read_only"] is not True:
        _fail("$.schema", "unsupported SSA memory plan")
    if isinstance(value["max_iterations"], bool) or not isinstance(value["max_iterations"], int) or not 1 <= value["max_iterations"] <= 16:
        _fail("$.max_iterations", "must be between 1 and 16")
    unified = validate_structured_memory_unified_plan_0_4(value["unified_plan"])
    if not isinstance(value["read_targets"], list) or not isinstance(value["write_sources"], list):
        _fail("$", "SSA bindings must be arrays")
    accesses = {item["operation_id"]: item for item in unified["accesses"]}
    scheduled_reads = [item["operation_id"] for item in unified["accesses"] if item["kind"] == "read"]
    scheduled_writes = [item["operation_id"] for item in unified["writes"]]
    bodies, types = _module_indexes(value)
    entrypoint = unified["entrypoint"]
    entry_body = bodies.get(entrypoint)
    entry_block = next(block for block in entry_body["blocks"] if block["name"] == entry_body["entry_block"])
    parameters = {parameter["name"]: parameter for parameter in entry_block["parameters"]}
    target_ids, destinations = [], []
    for index, target in enumerate(value["read_targets"]):
        path = f"$.read_targets[{index}]"
        base = {"operation_id", "target", "function", "type_sha256"}
        expected = base | ({"parameter"} if isinstance(target, dict) and target.get("target") == "parameter" else {"block", "ssa_operation", "input"})
        if isinstance(target, dict) and "occurrence" in target:
            expected.add("occurrence")
        if not isinstance(target, dict) or set(target) != expected:
            _fail(path, "read target members differ")
        access = accesses.get(target["operation_id"])
        if access is None or access["kind"] != "read" or access["type_sha256"] != target["type_sha256"]:
            _fail(path, "read target type differs from physical access")
        if target["target"] == "parameter":
            port = parameters.get(target["parameter"])
            valid = target["function"] == entrypoint and port is not None and port["type_sha256"] == target["type_sha256"]
            destination = ("parameter", target["parameter"])
        elif target["target"] == "operation_input":
            body = bodies.get(target["function"])
            operation = next((op for block in body["blocks"] if block["name"] == target["block"] for op in block["operations"] if op["id"] == target["ssa_operation"]), None) if body else None
            port = next((port for port in operation["inputs"] if port["name"] == target["input"]), None) if operation else None
            valid = port is not None and port["type_sha256"] == target["type_sha256"]
            destination = ("input", target["function"], target["block"], target["ssa_operation"], target["input"], target.get("occurrence"))
        else:
            valid = False
            destination = ()
        if "occurrence" in target and (isinstance(target["occurrence"], bool) or not isinstance(target["occurrence"], int) or not 0 <= target["occurrence"] <= 0xFFFFFFFF):
            _fail(f"{path}.occurrence", "must be a u32")
        if not valid:
            _fail(path, "invalid SSA read target")
        target_ids.append(target["operation_id"]); destinations.append(destination)
    if target_ids != scheduled_reads or len(destinations) != len(set(destinations)):
        _fail("$.read_targets", "targets must uniquely cover scheduled reads in order")
    declarations = {item["name"]: item for item in unified["schedule"]["module"]["interface"]["functions"]}
    result_type = types[declarations[entrypoint]["type_sha256"]]["result"]
    result_identity = next(identity for identity, descriptor in types.items() if descriptor == result_type)
    source_ids = []
    for index, source in enumerate(value["write_sources"]):
        path = f"$.write_sources[{index}]"; expected = {"operation_id", "source", "type_sha256"}
        if isinstance(source, dict) and source.get("source") == "operation":
            expected |= {"function", "block", "ssa_operation", "output"}
            if "occurrence" in source: expected.add("occurrence")
        if not isinstance(source, dict) or set(source) != expected:
            _fail(path, "write source members differ")
        access = accesses.get(source["operation_id"])
        valid = access is not None and access["kind"] == "write" and access["type_sha256"] == source["type_sha256"]
        if source["source"] == "return":
            valid = valid and source["type_sha256"] == result_identity
        elif source["source"] == "operation":
            body = bodies.get(source["function"])
            operation = next((op for block in body["blocks"] if block["name"] == source["block"] for op in block["operations"] if op["id"] == source["ssa_operation"]), None) if body else None
            port = next((port for port in operation["outputs"] if port["name"] == source["output"]), None) if operation else None
            valid = valid and port is not None and port["type_sha256"] == source["type_sha256"]
        else: valid = False
        if not valid: _fail(path, "invalid SSA write source")
        source_ids.append(source["operation_id"])
    if source_ids != scheduled_writes: _fail("$.write_sources", "sources must cover scheduled writes in order")
    unsigned = {key: member for key, member in value.items() if key != "plan_sha256"}
    if value["plan_sha256"] != canonical_hash(unsigned): _fail("$.plan_sha256", "SSA memory plan identity mismatch")
    return value


def build_structured_memory_ssa_plan_0_4(unified_plan: Any, read_targets: list[dict[str, Any]], write_sources: list[dict[str, Any]], max_iterations: int = 4) -> dict[str, Any]:
    unsigned = {"schema": "ailig.structured-memory-ssa-plan/0.4", "unified_plan": unified_plan, "read_targets": read_targets, "write_sources": write_sources, "max_iterations": max_iterations, "read_only": True}
    return validate_structured_memory_ssa_plan_0_4({**unsigned, "plan_sha256": canonical_hash(unsigned)})


def _structured_bindings(plan: dict[str, Any], reads: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[tuple[Any, ...], Any], list[dict[str, Any]]]:
    unified = plan["unified_plan"]; arguments = deepcopy(unified["arguments"]); read_by_id = {item["operation_id"]: item for item in reads}; overrides = {}; bindings = []
    body = next(body for body in unified["schedule"]["module"]["bodies"] if body["function"] == unified["entrypoint"]); entry = next(block for block in body["blocks"] if block["name"] == body["entry_block"]); indexes = {parameter["name"]: index for index, parameter in enumerate(entry["parameters"])}
    for target in plan["read_targets"]:
        value = read_by_id[target["operation_id"]]["value"]; binding = {**target, "value": value}; bindings.append(binding)
        if target["target"] == "parameter": arguments[indexes[target["parameter"]]] = {"type_sha256": target["type_sha256"], "value": value}
        else:
            key = (target["function"], target["block"], target["ssa_operation"], target["input"])
            if "occurrence" in target: key += (target["occurrence"],)
            overrides[key] = value
    return arguments, overrides, bindings


def _write_bindings(plan: dict[str, Any], structured: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    values: dict[tuple[str, str, str, str], list[Any]] = {}
    for item in structured["trace"]:
        if "operation" in item: values.setdefault((item["function"], item["block"], item["operation"], item["output"]), []).append(item["value"])
    writes, bindings = [], []
    templates = {item["operation_id"]: item for item in plan["unified_plan"]["writes"]}
    for source in plan["write_sources"]:
        if source["source"] == "return": value = structured["result"]["value"]
        else:
            matches = values.get((source["function"], source["block"], source["ssa_operation"], source["output"]), [])
            if not matches: _fail("$.write_sources", "SSA source was not executed")
            if "occurrence" not in source and len(matches) != 1: _fail("$.write_sources", "SSA source occurrence is ambiguous")
            occurrence = source.get("occurrence", 0)
            if occurrence >= len(matches): _fail("$.write_sources", "SSA source occurrence was not executed")
            value = matches[occurrence]
        writes.append({**templates[source["operation_id"]], "value": value}); bindings.append({**source, "value": value})
    return writes, bindings


def execute_structured_memory_ssa_plan_0_4(value: Any) -> dict[str, Any]:
    plan = validate_structured_memory_ssa_plan_0_4(value); base = plan["unified_plan"]; arguments = deepcopy(base["arguments"]); writes = deepcopy(base["writes"])
    for iteration in range(1, plan["max_iterations"] + 1):
        current = build_structured_memory_unified_plan_0_4(base["schedule"], base["entrypoint"], arguments, base["limits"], base["allocations"], base["accesses"], base["initial_regions"], writes)
        unified = execute_structured_memory_unified_plan_0_4(current); next_arguments, overrides, read_bindings = _structured_bindings(plan, unified["reads"])
        structured = execute_structured_linked_module_0_3(base["schedule"]["module"], base["entrypoint"], next_arguments, base["limits"], input_overrides=overrides)
        _, selection = select_structured_memory_operations_0_4(base["schedule"], structured["trace"]); next_writes, write_bindings = _write_bindings(plan, structured)
        if next_arguments == arguments and next_writes == writes and selection == unified["selection"]:
            unsigned = {"schema": "ailig.structured-memory-ssa-receipt/0.4", "plan_sha256": plan["plan_sha256"], "iterations": iteration, "structured_execution_sha256": structured["execution_sha256"], "unified_receipt": unified, "read_bindings": read_bindings, "write_bindings": write_bindings, "result": structured["result"], "read_only": True}
            return {**unsigned, "execution_sha256": canonical_hash(unsigned)}
        arguments, writes = next_arguments, next_writes
    _fail("$", "SSA/memory fixed point did not converge")
