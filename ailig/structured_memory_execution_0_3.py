"""Composite structured-result to typed-memory execution."""

from __future__ import annotations

from typing import Any

from ailig.memory_value_program_0_3 import (
    execute_memory_value_program_0_3,
    validate_memory_value_program_0_3,
)
from ailig.structured_linked_execution_limits_0_3 import (
    validate_structured_linked_execution_limits_0_3,
)
from ailig.structured_linked_executor_0_3 import (
    execute_structured_linked_module_0_3,
)
from ailig.structured_memory_binding_0_3 import (
    validate_structured_memory_binding_0_3,
)
from ailig.validator import ValidationError, canonical_hash


def _fail(path: str, message: str) -> None:
    raise ValidationError(path, message)


def validate_structured_memory_execution_plan_0_3(
    value: Any,
) -> dict[str, Any]:
    expected_root = {
        "schema", "binding", "value_program", "entrypoint", "arguments",
        "limits", "write_sources", "read_only", "execution_plan_sha256",
    }
    if isinstance(value, dict) and "read_targets" in value:
        expected_root.add("read_targets")
    if not isinstance(value, dict) or set(value) != expected_root:
        _fail("$", "structured memory execution plan members differ")
    if (
        value["schema"] != "ailig.structured-memory-execution-plan/0.3"
        or value["read_only"] is not True
        or not isinstance(value["arguments"], list)
        or not isinstance(value["write_sources"], list)
    ):
        _fail("$.schema", "unsupported structured memory execution plan")
    binding = validate_structured_memory_binding_0_3(value["binding"])
    memory = validate_memory_value_program_0_3(value["value_program"])
    validate_structured_linked_execution_limits_0_3(value["limits"])
    if memory["access_plan"] != binding["access_plan"]:
        _fail("$.value_program.access_plan", "memory plans differ")
    entrypoint = value["entrypoint"]
    module = binding["module"]
    if entrypoint not in module["entrypoints"]:
        _fail("$.entrypoint", "entrypoint is not exported")
    if any(
        placement["function"] != entrypoint
        for placement in binding["placements"]
    ):
        _fail("$.binding.placements", "memory binding differs from entrypoint")
    declarations = {
        function["name"]: function for function in module["interface"]["functions"]
    }
    descriptors = {
        item["type_sha256"]: item["type"]
        for item in module["interface"]["types"]
    }
    signature = descriptors[declarations[entrypoint]["type_sha256"]]
    result_identity = next(
        identity for identity, node in descriptors.items()
        if node == signature["result"]
    )
    writes = [
        operation["id"]
        for operation in memory["access_plan"]["program"]["operations"]
        if operation["op"] == "memory.write"
    ]
    access_by_id = {
        access["operation_id"]: access
        for access in memory["access_plan"]["accesses"]
    }
    identities = []
    for index, source in enumerate(value["write_sources"]):
        path = f"$.write_sources[{index}]"
        expected = {"operation_id", "source", "type_sha256"}
        if isinstance(source, dict) and source.get("source") == "operation":
            expected |= {"function", "block", "ssa_operation", "output"}
            if "occurrence" in source:
                expected.add("occurrence")
        if not isinstance(source, dict) or set(source) != expected:
            _fail(path, "write source members differ")
        identity = source["operation_id"]
        if identity not in access_by_id:
            _fail(f"{path}.operation_id", "unknown memory access")
        if source["source"] == "return":
            if (
                source["type_sha256"] != result_identity
                or access_by_id[identity]["type_sha256"] != result_identity
            ):
                _fail(path, "write source differs from function return")
        elif source["source"] == "operation":
            if (
                "occurrence" in source
                and (
                    isinstance(source["occurrence"], bool)
                    or not isinstance(source["occurrence"], int)
                    or not 0 <= source["occurrence"] <= 0xFFFFFFFF
                )
            ):
                _fail(f"{path}.occurrence", "must be a u32")
            body = next(
                (
                    body for body in module["bodies"]
                    if body["function"] == source["function"]
                ),
                None,
            )
            block = next(
                (
                    block for block in body["blocks"]
                    if block["name"] == source["block"]
                ),
                None,
            ) if body is not None else None
            operation = next(
                (
                    operation for operation in block["operations"]
                    if operation["id"] == source["ssa_operation"]
                ),
                None,
            ) if block is not None else None
            output = (
                next(
                    (
                        output for output in operation["outputs"]
                        if output["name"] == source["output"]
                    ),
                    None,
                )
                if operation is not None
                else None
            )
            if (
                operation is None
                or output is None
                or output["type_sha256"] != source["type_sha256"]
                or access_by_id[identity]["type_sha256"]
                != source["type_sha256"]
            ):
                _fail(path, "invalid internal SSA source")
        else:
            _fail(path, "unsupported write source")
        identities.append(identity)
    if identities != writes:
        _fail("$.write_sources", "sources must cover writes in program order")
    if "read_targets" in value:
        if not isinstance(value["read_targets"], list):
            _fail("$.read_targets", "must be an array")
        reads = [
            operation["id"]
            for operation in memory["access_plan"]["program"]["operations"]
            if operation["op"] == "memory.read"
        ]
        body = next(
            body for body in module["bodies"]
            if body["function"] == entrypoint
        )
        entry = next(
            block for block in body["blocks"]
            if block["name"] == body["entry_block"]
        )
        parameters = {
            parameter["name"]: (index, parameter["type_sha256"])
            for index, parameter in enumerate(entry["parameters"])
        }
        targets = []
        target_identities = []
        for index, target in enumerate(value["read_targets"]):
            path = f"$.read_targets[{index}]"
            if not isinstance(target, dict):
                _fail(path, "read target members differ")
            expected = {
                "operation_id", "target", "function", "type_sha256",
            }
            if target.get("target") == "parameter":
                expected.add("parameter")
            elif target.get("target") == "operation_input":
                expected.update({"block", "ssa_operation", "input"})
                if "occurrence" in target:
                    expected.add("occurrence")
            if set(target) != expected:
                _fail(path, "read target members differ")
            operation_id = target["operation_id"]
            access = access_by_id.get(operation_id)
            valid = (
                access is not None
                and access["kind"] == "read"
                and access["type_sha256"] == target["type_sha256"]
            )
            if target["target"] == "parameter":
                parameter = parameters.get(target["parameter"])
                valid = (
                    valid
                    and target["function"] == entrypoint
                    and parameter is not None
                    and parameter[1] == target["type_sha256"]
                    and parameter[0] < len(value["arguments"])
                    and value["arguments"][parameter[0]].get("type_sha256")
                    == target["type_sha256"]
                )
                target_identity = ("parameter", target["parameter"])
            else:
                if (
                    "occurrence" in target
                    and (
                        isinstance(target["occurrence"], bool)
                        or not isinstance(target["occurrence"], int)
                        or not 0 <= target["occurrence"] <= 0xFFFFFFFF
                    )
                ):
                    _fail(f"{path}.occurrence", "must be a u32")
                target_body = next(
                    (
                        candidate for candidate in module["bodies"]
                        if candidate["function"] == target["function"]
                    ),
                    None,
                )
                operation = next(
                    (
                        operation
                        for block in target_body["blocks"]
                        if block["name"] == target["block"]
                        for operation in block["operations"]
                        if operation["id"] == target["ssa_operation"]
                    ),
                    None,
                ) if target_body is not None else None
                port = next(
                    (
                        port for port in operation["inputs"]
                        if port["name"] == target["input"]
                    ),
                    None,
                ) if operation is not None else None
                valid = (
                    valid
                    and target_body is not None
                    and port is not None
                    and port["type_sha256"] == target["type_sha256"]
                )
                target_identity = (
                    "operation_input", target["function"], target["block"],
                    target["ssa_operation"], target["input"],
                    target.get("occurrence"),
                )
            if not valid:
                _fail(path, "invalid read-to-parameter target")
            targets.append(operation_id)
            target_identities.append(target_identity)
        if targets != reads:
            _fail("$.read_targets", "targets must cover reads in program order")
        if len(target_identities) != len(set(target_identities)):
            _fail("$.read_targets", "read targets must be unique")
    unsigned = {
        key: member for key, member in value.items()
        if key != "execution_plan_sha256"
    }
    if value["execution_plan_sha256"] != canonical_hash(unsigned):
        _fail("$.execution_plan_sha256", "execution plan identity mismatch")
    return value


def build_structured_memory_execution_plan_0_3(
    binding: dict[str, Any],
    value_program: dict[str, Any],
    entrypoint: str,
    arguments: list[dict[str, Any]],
    limits: dict[str, Any],
    write_sources: list[dict[str, Any]],
    read_targets: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.structured-memory-execution-plan/0.3",
        "binding": binding,
        "value_program": value_program,
        "entrypoint": entrypoint,
        "arguments": arguments,
        "limits": limits,
        "write_sources": write_sources,
        "read_only": True,
    }
    if read_targets is not None:
        unsigned["read_targets"] = read_targets
    return validate_structured_memory_execution_plan_0_3(
        {
            **unsigned,
            "execution_plan_sha256": canonical_hash(unsigned),
        }
    )


def execute_structured_memory_plan_0_3(
    value: dict[str, Any],
) -> dict[str, Any]:
    plan = validate_structured_memory_execution_plan_0_3(value)
    memory = execute_memory_value_program_0_3(plan["value_program"])
    arguments = [dict(argument) for argument in plan["arguments"]]
    read_bindings = []
    input_overrides = {}
    if "read_targets" in plan:
        body = next(
            body for body in plan["binding"]["module"]["bodies"]
            if body["function"] == plan["entrypoint"]
        )
        entry = next(
            block for block in body["blocks"]
            if block["name"] == body["entry_block"]
        )
        parameter_indexes = {
            parameter["name"]: index
            for index, parameter in enumerate(entry["parameters"])
        }
        read_values = {
            item["operation_id"]: item for item in memory["reads"]
        }
        for target in plan["read_targets"]:
            read = read_values[target["operation_id"]]
            binding = {
                key: member for key, member in target.items()
                if key != "operation_id"
            }
            binding.update({
                "operation_id": target["operation_id"],
                "value": read["value"],
            })
            read_bindings.append(binding)
            if target["target"] == "parameter":
                argument_index = parameter_indexes[target["parameter"]]
                arguments[argument_index] = {
                    "type_sha256": target["type_sha256"],
                    "value": read["value"],
                }
            else:
                override_key = (
                    target["function"], target["block"],
                    target["ssa_operation"], target["input"],
                )
                if "occurrence" in target:
                    override_key = (*override_key, target["occurrence"])
                input_overrides[override_key] = read["value"]
    structured = execute_structured_linked_module_0_3(
        plan["binding"]["module"],
        plan["entrypoint"],
        arguments,
        plan["limits"],
        input_overrides=input_overrides,
    )
    execution_counts: dict[tuple[str, str, str], int] = {}
    for item in structured["trace"]:
        if "operation" in item:
            key = (item["function"], item["block"], item["operation"])
            expected_occurrence = execution_counts.get(key, 0)
            if item["occurrence"] != expected_occurrence:
                _fail("$.trace", "operation occurrence sequence differs")
            execution_counts[key] = expected_occurrence + 1
    for target in plan.get("read_targets", []):
        if target["target"] == "operation_input":
            count = execution_counts.get(
                (
                target["function"],
                target["block"],
                target["ssa_operation"],
                ),
                0,
            )
            if not count:
                _fail("$.read_targets", "direct SSA target was not executed")
            if "occurrence" not in target and count != 1:
                _fail("$.read_targets", "direct SSA target occurrence is ambiguous")
            if target.get("occurrence", 0) >= count:
                _fail(
                    "$.read_targets",
                    "direct SSA target occurrence was not executed",
                )
    write_values = {
        write["operation_id"]: write["value"]
        for write in plan["value_program"]["writes"]
    }
    operation_values: dict[tuple[str, str, str, str], list[Any]] = {}
    for item in structured["trace"]:
        if "operation" in item:
            key = (
                item["function"],
                item["block"],
                item["operation"],
                item["output"],
            )
            values = operation_values.setdefault(key, [])
            if item["occurrence"] != len(values):
                _fail("$.trace", "operation occurrence sequence differs")
            values.append(item["value"])

    for source in plan["write_sources"]:
        if source["source"] == "return":
            expected = structured["result"]["value"]
        else:
            key = (
                source["function"], source["block"],
                source["ssa_operation"], source["output"],
            )
            matches = operation_values.get(key, [])
            if not matches:
                _fail("$.write_sources", "SSA export was not executed")
            if "occurrence" not in source:
                if len(matches) != 1:
                    _fail("$.write_sources", "SSA export occurrence is ambiguous")
                expected = matches[0]
            elif source["occurrence"] >= len(matches):
                _fail("$.write_sources", "SSA export occurrence was not executed")
            else:
                expected = matches[source["occurrence"]]
        if write_values[source["operation_id"]] != expected:
            _fail(
                "$.value_program.writes",
                "declared write differs from structured SSA source",
            )
    unsigned = {
        "schema": "ailig.structured-memory-execution-receipt/0.3",
        "execution_plan_sha256": plan["execution_plan_sha256"],
        "structured_execution_sha256": structured["execution_sha256"],
        "memory_execution_sha256": memory["execution_sha256"],
        "result": structured["result"],
        "reads": memory["reads"],
        "final_regions": memory["final_regions"],
        "read_bindings": read_bindings,
        "read_only": True,
    }
    return {**unsigned, "execution_sha256": canonical_hash(unsigned)}
