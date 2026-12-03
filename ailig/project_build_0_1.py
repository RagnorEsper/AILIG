"""Reproducible, self-contained AILIG project build artifact 0.1."""

from __future__ import annotations

import re
from typing import Any

from ailig.g_function_source_map_0_2 import compile_g_function_with_source_map_0_2
from ailig.project_manifest_0_1 import validate_project_manifest_0_1
from ailig.linked_module_0_2 import build_linked_module_0_2
from ailig.linked_execution_requirements_0_2 import build_linked_execution_requirements_0_2
from ailig.linked_execution_outcome_0_2 import build_linked_execution_limits_0_2, execute_linked_module_outcome_0_2
from ailig.validator import ValidationError, canonical_hash

HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def build_project_build_0_1(project: dict[str, Any], source: str) -> dict[str, Any]:
    validate_project_manifest_0_1(project)
    interface, bodies, source_map = compile_g_function_with_source_map_0_2(
        source, source_name=project["entry"]
    )
    unsigned = {
        "schema": "ailig.project-build/0.1",
        "project": project,
        "source": {
            "path": project["entry"], "text": source,
            "source_sha256": source_map["source_sha256"],
        },
        "interface": interface,
        "bodies": bodies,
        "source_map": source_map,
        "read_only": True,
    }
    return validate_project_build_0_1(
        {**unsigned, "build_sha256": canonical_hash(unsigned)}
    )


def validate_project_build_0_1(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "project", "source", "interface", "bodies", "source_map",
        "read_only", "build_sha256",
    }:
        raise ValidationError("$", "invalid project build fields")
    if value["schema"] != "ailig.project-build/0.1" or value["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported or mutating project build")
    project = validate_project_manifest_0_1(value["project"])
    source = value["source"]
    if not isinstance(source, dict) or set(source) != {"path", "text", "source_sha256"}:
        raise ValidationError("$.source", "invalid build source")
    if source["path"] != project["entry"] or not isinstance(source["text"], str):
        raise ValidationError("$.source.path", "build source differs from project entry")
    if not isinstance(source["source_sha256"], str) or not HASH_RE.fullmatch(source["source_sha256"]):
        raise ValidationError("$.source.source_sha256", "invalid source identity")
    try:
        interface, bodies, source_map = compile_g_function_with_source_map_0_2(
            source["text"], source_name=source["path"]
        )
    except ValueError as error:
        raise ValidationError("$.source.text", f"source does not compile: {error}") from error
    if value["interface"] != interface or value["bodies"] != bodies or value["source_map"] != source_map:
        raise ValidationError("$.interface", "build compilation members mismatch")
    if source["source_sha256"] != source_map["source_sha256"]:
        raise ValidationError("$.source.source_sha256", "source identity mismatch")
    identity = value["build_sha256"]
    if not isinstance(identity, str) or not HASH_RE.fullmatch(identity):
        raise ValidationError("$.build_sha256", "invalid build identity")
    unsigned = dict(value)
    del unsigned["build_sha256"]
    if identity != canonical_hash(unsigned):
        raise ValidationError("$.build_sha256", "build identity mismatch")
    return value


def execute_project_build_values_0_1(build: dict[str, Any], values: list[Any]) -> dict[str, Any]:
    validate_project_build_0_1(build)
    entrypoint = build["project"]["entrypoint"]
    body = build["bodies"].get(entrypoint)
    if body is None:
        raise ValidationError("$.project.entrypoint", "entrypoint body is absent")
    arguments = []
    for index, value in enumerate(values):
        if index < len(body["parameters"]):
            parameter = body["parameters"][index]
            name, identity = parameter["name"], parameter["type_sha256"]
        else:
            name, identity = f"extra-{index:03d}", "0" * 64
        arguments.append({"name": name, "type_sha256": identity, "value": value})
    linked = build_linked_module_0_2(build["interface"], build["bodies"])
    requirements = build_linked_execution_requirements_0_2(linked)
    requirement = next(item for item in requirements["entrypoints"] if item["name"] == entrypoint)
    limits = build_linked_execution_limits_0_2(
        requirement["call_depth"], requirement["operations"], requirement["trace_entries"],
        requirement["argument_bytes"], requirement["peak_live_value_bytes"],
    )
    return execute_linked_module_outcome_0_2(linked, entrypoint, arguments, limits)
