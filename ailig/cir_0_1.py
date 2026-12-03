"""CIR 0.1 codec for the shared semantic representation."""

from __future__ import annotations

from typing import Any

from ailig.semantic_ir import Literal, Operation, Port, SemanticModule
from ailig.validator import ValidationError, validate_module


def _port(port: Port) -> dict[str, Any]:
    value: dict[str, Any] = {"name": port.name, "type": port.value_type}
    if port.source is not None:
        value["from"] = port.source
    if port.literal is not None:
        value["value"] = port.literal.value
    return value


def _decode_port(value: dict[str, Any]) -> Port:
    literal = Literal(value["value"]) if "value" in value else None
    return Port(
        value["name"],
        value["type"],
        source=value.get("from"),
        literal=literal,
    )


def decode_0_1(document: dict[str, Any]) -> SemanticModule:
    """Validate and decode a pure CIR 0.1 document into semantic IR."""
    validated = validate_module(document)
    if validated["profile"] != "pure":
        raise ValidationError("$.profile", "semantic CIR 0.1 projection requires profile pure")

    module = SemanticModule(
        validated["module"],
        tuple(validated["entrypoints"]),
        tuple(
            Operation(
                operation["id"],
                operation["op"],
                tuple(_decode_port(port) for port in operation["inputs"]),
                tuple(_decode_port(port) for port in operation["outputs"]),
            )
            for operation in validated["operations"]
        ),
    )
    return module.validate()


def encode_0_1(module: SemanticModule, *, source_name: str) -> dict[str, Any]:
    module.validate()
    document = {
        "schema": "ailig.module/0.1",
        "module": module.id,
        "profile": "pure",
        "capabilities": [],
        "operations": [
            {
                "id": operation.id,
                "op": operation.opcode,
                "inputs": [_port(port) for port in operation.inputs],
                "outputs": [_port(port) for port in operation.outputs],
                "effects": [],
                "contracts": [],
            }
            for operation in module.operations
        ],
        "entrypoints": list(module.entrypoints),
        "provenance": {
            "author": "CDBOS AILIG-G bootstrap",
            "license": "Apache-2.0",
            "source": source_name,
        },
    }
    return validate_module(document)
