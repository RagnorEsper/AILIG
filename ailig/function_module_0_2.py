"""CIR 0.2 projection of format-neutral semantic functions."""

from __future__ import annotations

from typing import Any

from ailig.cir_0_2 import INPUT_NAMES
from ailig.semantic_ir import SemanticFunctionModule
from ailig.type_system_0_2 import build_language_type_descriptor
from ailig.typed_function_body_0_2 import build_typed_function_body
from ailig.typed_module_0_2 import build_typed_module_interface


def encode_function_module_0_2(
    module: SemanticFunctionModule,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Atomically project one semantic module into an interface and its bodies."""
    module.validate()
    used_types = sorted(
        {
            value_type
            for function in module.functions
            for value_type in (
                function.result_type,
                *(parameter.value_type for parameter in function.parameters),
                *(
                    port.value_type
                    for operation in function.operations
                    for port in (*operation.inputs, *operation.outputs)
                ),
            )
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
    signatures: dict[str, dict[str, Any]] = {}
    for function in module.functions:
        signature = build_language_type_descriptor(
            "pure",
            {
                "kind": "function",
                "parameters": [
                    {"kind": "primitive", "name": parameter.value_type}
                    for parameter in function.parameters
                ],
                "result": {"kind": "primitive", "name": function.result_type},
                "effects": [],
                "abi": "ailig",
            },
        )
        signatures[function.name] = signature
        descriptors.append(signature)
    descriptors = sorted(
        {descriptor["type_sha256"]: descriptor for descriptor in descriptors}.values(),
        key=lambda descriptor: descriptor["type_sha256"],
    )
    interface = build_typed_module_interface(
        module.id,
        "pure",
        descriptors,
        [
            {
                "name": function.name,
                "type_sha256": signatures[function.name]["type_sha256"],
                "export": function.exported,
            }
            for function in module.functions
        ],
    )
    bodies: dict[str, dict[str, Any]] = {}
    for function in module.functions:
        parameters = [
            {
                "name": parameter.name,
                "type_sha256": identities[parameter.value_type],
            }
            for parameter in function.parameters
        ]
        operations = []
        for operation in function.operations:
            names = (
                tuple(port.name for port in operation.inputs)
                if operation.opcode == "call.pure"
                else INPUT_NAMES[operation.opcode]
            )
            if operation.opcode in {"const.int", "const.bool"}:
                output = operation.outputs[0]
                inputs = [
                    {
                        "name": "literal",
                        "type_sha256": identities[output.value_type],
                        "literal": output.literal.value,
                    }
                ]
            else:
                inputs = [
                    {
                        "name": name,
                        "type_sha256": identities[port.value_type],
                        "source": (
                            port.source
                            if port.source.startswith("param:")
                            else f"{port.source}:value"
                        ),
                    }
                    for port, name in zip(operation.inputs, names, strict=True)
                ]
                inputs.sort(key=lambda port: port["name"])
            encoded_operation = {
                    "id": operation.id,
                    "op": operation.opcode,
                    "inputs": inputs,
                    "outputs": [
                        {
                            "name": "value",
                            "type_sha256": identities[port.value_type],
                        }
                        for port in operation.outputs
                    ],
                    "effects": [],
                }
            if operation.callee is not None:
                encoded_operation["callee"] = operation.callee
            operations.append(encoded_operation)
        bodies[function.name] = build_typed_function_body(
            interface, function.name, parameters, operations
        )
    return interface, bodies
