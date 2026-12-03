"""Content-addressed multi-function modules for structured AILIG 0.3."""
from __future__ import annotations

from typing import Any
from ailig.indirect_call_0_4 import targets
from ailig.call_graph_0_4 import validate as validate_call_graph

from ailig.structured_control_flow_0_3 import (
    validate_structured_function_body_0_3,
)
from ailig.validator import (
    ValidationError,
    canonical_hash,
    validate_typed_module_interface,
    validate_typed_module_interface_0_3,
)


def validate_structured_linked_module_0_3(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "interface", "bodies", "entrypoints", "read_only",
        "linked_sha256",
    }:
        raise ValidationError("$", "structured linked module members differ")
    if (
        value["schema"] != "ailig.structured-linked-module/0.3"
        or value["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported structured linked module")
    interface = (validate_typed_module_interface_0_3(value["interface"]) if isinstance(value.get("interface"), dict) and value["interface"].get("schema") == "ailig.typed-module-interface/0.3" else validate_typed_module_interface(value["interface"]))
    if not isinstance(value["bodies"], list) or not value["bodies"]:
        raise ValidationError("$.bodies", "must be a nonempty array")
    bodies: dict[str, dict[str, Any]] = {}
    for index, raw in enumerate(value["bodies"]):
        body = validate_structured_function_body_0_3(raw)
        name = body["function"]
        if body["interface"] != interface or name in bodies:
            raise ValidationError(
                f"$.bodies[{index}]", "duplicate body or interface mismatch"
            )
        bodies[name] = body
    declarations = [item["name"] for item in interface["functions"]]
    if list(bodies) != declarations:
        raise ValidationError(
            "$.bodies", "bodies must cover declarations in canonical order"
        )
    exports = [
        item["name"] for item in interface["functions"] if item["export"]
    ]
    if (
        not isinstance(value["entrypoints"], list)
        or value["entrypoints"] != sorted(set(value["entrypoints"]))
        or not value["entrypoints"]
        or any(name not in exports for name in value["entrypoints"])
    ):
        raise ValidationError("$.entrypoints", "invalid structured entrypoints")
    edges: dict[str, set[str]] = {name: set() for name in bodies}
    for name, body in bodies.items():
        for block in body["blocks"]:
            for operation in block["operations"]:
                if operation["op"] == "call.table":
                    edges[name].update(targets(operation))
                if operation["op"] == "call.pure":
                    callee = operation["callee"]
                    if callee not in bodies:
                        raise ValidationError(
                            f"$.bodies.{name}", "call target body is missing"
                        )
                    edges[name].add(callee)
    validate_call_graph(edges)
    unsigned = {
        key: member for key, member in value.items()
        if key != "linked_sha256"
    }
    if value["linked_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.linked_sha256", "structured linked identity mismatch")
    return value


def build_structured_linked_module_0_3(
    interface: dict[str, Any],
    bodies: dict[str, dict[str, Any]],
    entrypoints: list[str] | None = None,
) -> dict[str, Any]:
    declarations = [item["name"] for item in interface["functions"]]
    exports = [
        item["name"] for item in interface["functions"] if item["export"]
    ]
    unsigned = {
        "schema": "ailig.structured-linked-module/0.3",
        "interface": interface,
        "bodies": [bodies[name] for name in declarations],
        "entrypoints": sorted(
            exports if entrypoints is None else entrypoints
        ),
        "read_only": True,
    }
    return validate_structured_linked_module_0_3(
        {**unsigned, "linked_sha256": canonical_hash(unsigned)}
    )
