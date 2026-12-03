"""Normative operation registry and executable drift checks for AILIG 0.3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ailig.memory_model_0_3 import MEMORY_UNSAFE_OPERATIONS_0_3
from ailig.memory_program_0_3 import MEMORY_TEMPORAL_OPERATIONS_0_3
from ailig.structured_control_flow_0_3 import STRUCTURED_OPERATIONS_0_3
from ailig.typed_function_body_0_3 import OPCODES as BOUNDED_OPERATIONS_0_3


ROOT = Path(__file__).resolve().parent
REGISTRY_PATH = ROOT / "spec" / "OPERATION_REGISTRY_0_3.json"
STRUCTURED_SCHEMA_PATH = (
    ROOT / "schemas" / "structured-function-body-0.3.schema.json"
)
MEMORY_SCHEMA_PATH = ROOT / "schemas" / "memory-model-0.3.schema.json"
MEMORY_PROGRAM_SCHEMA_PATH = (
    ROOT / "schemas" / "memory-program-0.3.schema.json"
)


def load_operation_registry_0_3() -> dict[str, Any]:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    if set(registry) != {
        "schema",
        "supersedes",
        "cir_lineage",
        "operations",
        "admission_sets",
    }:
        raise ValueError("operation registry 0.3 members differ")
    if (
        registry["schema"] != "ailig.operation-registry/0.3"
        or registry["supersedes"] != "ailig.operation-registry/0.1"
        or list(registry["cir_lineage"]) != ["0.1", "0.2", "0.3"]
    ):
        raise ValueError("unsupported operation registry lineage")
    profiles = {"pure", "hosted", "systems", "freestanding"}
    operations = registry["operations"]
    if not isinstance(operations, dict) or not operations:
        raise ValueError("operation registry must not be empty")
    for name, definition in operations.items():
        if set(definition) != {
            "class",
            "profiles",
            "effects",
            "signature",
            "constraint",
        }:
            raise ValueError(f"operation {name} members differ")
        if (
            not definition["profiles"]
            or not set(definition["profiles"]) <= profiles
            or len(definition["profiles"]) != len(set(definition["profiles"]))
            or not isinstance(definition["effects"], list)
            or not isinstance(definition["signature"], str)
            or not definition["signature"]
            or not isinstance(definition["constraint"], str)
            or not definition["constraint"]
        ):
            raise ValueError(f"operation {name} is invalid")
    for name, admitted in registry["admission_sets"].items():
        if (
            admitted != sorted(set(admitted))
            or not set(admitted) <= set(operations)
        ):
            raise ValueError(f"admission set {name} is invalid")
    return registry


def assert_operation_registry_0_3_synced() -> None:
    from ailig.memory_operations_0_4 import OPERATIONS as MEMORY_VALUE_OPERATIONS
    registry = load_operation_registry_0_3()
    if set(registry["admission_sets"]["structured_memory_0_4"]) != MEMORY_VALUE_OPERATIONS:
        raise ValueError("Python memory value operations differ from registry")
    admissions = registry["admission_sets"]
    structured = set(admissions["structured_block_0_3"]) | set(admissions["char_semantics_0_3"]) | set(admissions["soft_float_structured_0_4"]) | set(admissions["systems_integer_0_4"]) | set(admissions["indirect_call_0_4"]) | set(admissions["recursive_graph_0_4"])
    memory = set(admissions["memory_unsafe_0_3"])
    temporal = set(admissions["memory_temporal_0_3"])
    bounded = set(admissions["bounded_body_0_3"])
    if bounded != BOUNDED_OPERATIONS_0_3:
        raise ValueError("Python bounded operations differ from registry")
    if structured != STRUCTURED_OPERATIONS_0_3:
        raise ValueError("Python structured operations differ from registry")
    if memory != MEMORY_UNSAFE_OPERATIONS_0_3:
        raise ValueError("Python memory operations differ from registry")
    if temporal != MEMORY_TEMPORAL_OPERATIONS_0_3:
        raise ValueError(
            "Python temporal memory operations differ from registry"
        )

    structured_schema = json.loads(
        STRUCTURED_SCHEMA_PATH.read_text(encoding="utf-8")
    )
    schema_operations = set(
        structured_schema["$defs"]["local-operation"]["properties"]["op"][
            "enum"
        ]
    )
    schema_operations.add(
        structured_schema["$defs"]["call-operation"]["properties"]["op"][
            "const"
        ]
    )
    schema_operations.add(structured_schema["$defs"]["table-call-operation"]["properties"]["op"]["const"])
    if schema_operations != structured:
        raise ValueError("structured schema operations differ from registry")

    memory_schema = json.loads(
        MEMORY_SCHEMA_PATH.read_text(encoding="utf-8")
    )
    schema_memory = set(
        memory_schema["properties"]["unsafe_operations"]["items"]["enum"]
    )
    if schema_memory != memory:
        raise ValueError("memory schema operations differ from registry")

    memory_program_schema = json.loads(
        MEMORY_PROGRAM_SCHEMA_PATH.read_text(encoding="utf-8")
    )
    schema_temporal = set(
        memory_program_schema["$defs"]["region-operation"]["properties"][
            "op"
        ]["enum"]
    )
    schema_temporal.update(
        memory_program_schema["$defs"]["loan-operation"]["properties"][
            "op"
        ]["enum"]
    )
    if schema_temporal != temporal:
        raise ValueError(
            "temporal memory schema operations differ from registry"
        )


if __name__ == "__main__":
    assert_operation_registry_0_3_synced()
