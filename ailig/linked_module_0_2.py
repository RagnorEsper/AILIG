"""Content-addressed linked modules for executable multi-function CIR 0.2."""

from __future__ import annotations

from typing import Any

from ailig.validator import (
    ValidationError,
    canonical_hash,
    validate_typed_function_body,
    validate_typed_module_interface,
)


def validate_linked_module_0_2(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "interface",
        "bodies",
        "entrypoints",
        "read_only",
        "linked_sha256",
    }:
        raise ValidationError("$", "invalid linked module keys")
    if (
        value["schema"] != "ailig.linked-module/0.2"
        or value["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported linked module")
    interface = validate_typed_module_interface(value["interface"])
    if not isinstance(value["bodies"], list) or not value["bodies"]:
        raise ValidationError("$.bodies", "must be a nonempty array")
    bodies: dict[str, dict[str, Any]] = {}
    for index, raw in enumerate(value["bodies"]):
        body = validate_typed_function_body(raw)
        name = body["function"]
        if body["interface"] != interface or name in bodies:
            raise ValidationError(
                f"$.bodies[{index}]", "duplicate body or interface mismatch"
            )
        bodies[name] = body
    declarations = [function["name"] for function in interface["functions"]]
    if list(bodies) != declarations:
        raise ValidationError(
            "$.bodies", "bodies must exactly cover declarations in canonical order"
        )
    entrypoints = value["entrypoints"]
    exports = [
        function["name"]
        for function in interface["functions"]
        if function["export"] is True
    ]
    if (
        not isinstance(entrypoints, list)
        or entrypoints != sorted(set(entrypoints))
        or any(name not in exports for name in entrypoints)
        or not entrypoints
    ):
        raise ValidationError(
            "$.entrypoints", "entrypoints must be nonempty exported functions"
        )
    edges: dict[str, set[str]] = {name: set() for name in bodies}
    for name, body in bodies.items():
        for operation in body["operations"]:
            if operation["op"] == "call.pure":
                callee = operation["callee"]
                if callee not in bodies:
                    raise ValidationError(
                        f"$.bodies.{name}", "call target body is missing"
                    )
                edges[name].add(callee)
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(name: str) -> None:
        if name in visiting:
            raise ValidationError("$.bodies", "linked call graph must be acyclic")
        if name in visited:
            return
        visiting.add(name)
        for target in sorted(edges[name]):
            visit(target)
        visiting.remove(name)
        visited.add(name)

    for name in sorted(edges):
        visit(name)
    unsigned = {key: item for key, item in value.items() if key != "linked_sha256"}
    if value["linked_sha256"] != canonical_hash(unsigned):
        raise ValidationError("$.linked_sha256", "linked module identity mismatch")
    return value


def build_linked_module_0_2(
    interface: dict[str, Any],
    bodies: dict[str, dict[str, Any]],
    entrypoints: list[str] | None = None,
) -> dict[str, Any]:
    declarations = [function["name"] for function in interface["functions"]]
    exports = [
        function["name"] for function in interface["functions"] if function["export"]
    ]
    unsigned = {
        "schema": "ailig.linked-module/0.2",
        "interface": interface,
        "bodies": [bodies[name] for name in declarations],
        "entrypoints": sorted(exports if entrypoints is None else entrypoints),
        "read_only": True,
    }
    return validate_linked_module_0_2(
        {**unsigned, "linked_sha256": canonical_hash(unsigned)}
    )
