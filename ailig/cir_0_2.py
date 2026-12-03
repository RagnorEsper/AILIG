"""CIR 0.2 encoder for the shared semantic representation."""

from __future__ import annotations

from typing import Any

from ailig.semantic_ir import SemanticModule
from ailig.type_system_0_2 import build_language_type_descriptor
from ailig.typed_function_body_0_2 import build_typed_function_body
from ailig.typed_module_0_2 import build_typed_module_interface


INPUT_NAMES = {
    "const.int": ("literal",),
    "const.bool": ("literal",),
    "arith.add": ("left", "right"),
    "arith.sub": ("left", "right"),
    "arith.mul": ("left", "right"),
    "cmp.eq": ("left", "right"),
    "cmp.lt": ("left", "right"),
    # Semantic argument order is condition, true, false. The encoded ports are
    # sorted below because CIR 0.2 requires canonical lexical port order.
    "value.select": ("condition", "if_true", "if_false"),
    "result.return": ("value",),
}


def _reachable_operations(module: SemanticModule) -> frozenset[str]:
    by_id = {operation.id: operation for operation in module.operations}
    pending = list(module.entrypoints)
    reachable: set[str] = set()
    while pending:
        operation_id = pending.pop()
        if operation_id in reachable:
            continue
        reachable.add(operation_id)
        pending.extend(
            port.source
            for port in by_id[operation_id].inputs
            if port.source is not None
        )
    return frozenset(reachable)


def encode_0_2(module: SemanticModule) -> tuple[dict[str, Any], dict[str, Any]]:
    module.validate()
    by_id = {operation.id: operation for operation in module.operations}
    returned = by_id[module.entrypoints[0]]
    if returned.opcode != "result.return" or len(returned.inputs) != 1:
        raise ValueError("CIR 0.2 bootstrap requires one result.return entrypoint")
    result_type = returned.inputs[0].value_type
    reachable = _reachable_operations(module)
    used_types = sorted(
        {
            port.value_type
            for operation in module.operations
            if operation.id in reachable
            for port in (*operation.inputs, *operation.outputs)
        }
    )
    descriptors = [
        build_language_type_descriptor(
            "pure", {"kind": "primitive", "name": value_type}
        )
        for value_type in used_types
    ]
    identities = {
        descriptor["type"]["name"]: descriptor["type_sha256"]
        for descriptor in descriptors
    }
    signature = build_language_type_descriptor(
        "pure",
        {
            "kind": "function",
            "parameters": [],
            "result": {"kind": "primitive", "name": result_type},
            "effects": [],
            "abi": "ailig",
        },
    )
    descriptors.append(signature)
    descriptors.sort(key=lambda descriptor: descriptor["type_sha256"])
    interface = build_typed_module_interface(
        module.id,
        "pure",
        descriptors,
        [{"name": "main", "type_sha256": signature["type_sha256"], "export": True}],
    )
    operations = []
    for operation in module.operations:
        if operation.id not in reachable:
            continue
        names = INPUT_NAMES[operation.opcode]
        if operation.opcode in {"const.int", "const.bool"}:
            output = operation.outputs[0]
            if output.literal is None:
                raise ValueError(f"{operation.id}: constant has no literal")
            inputs = [
                {
                    "name": "literal",
                    "type_sha256": identities[output.value_type],
                    "literal": output.literal.value,
                }
            ]
        else:
            if len(operation.inputs) != len(names):
                raise ValueError(f"{operation.id}: wrong semantic arity")
            inputs = [
                {
                    "name": name,
                    "type_sha256": identities[port.value_type],
                    "source": f"{port.source}:value",
                }
                for port, name in zip(operation.inputs, names, strict=True)
            ]
            inputs.sort(key=lambda port: port["name"])
        operations.append(
            {
                "id": operation.id,
                "op": operation.opcode,
                "inputs": inputs,
                "outputs": [
                    {"name": "value", "type_sha256": identities[port.value_type]}
                    for port in operation.outputs
                ],
                "effects": [],
            }
        )
    body = build_typed_function_body(interface, "main", [], operations)
    return interface, body
