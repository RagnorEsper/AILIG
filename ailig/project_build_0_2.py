"""Reproducible, self-contained multi-source AILIG project build 0.2."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Mapping

from ailig.g_module_set_0_2 import (
    build_g_module_set_source_map_0_2,
    compile_g_module_set_0_2,
)
from ailig.linked_execution_outcome_0_2 import (
    build_linked_execution_limits_0_2,
    execute_linked_module_outcome_0_2,
)
from ailig.linked_execution_requirements_0_2 import build_linked_execution_requirements_0_2
from ailig.linked_module_0_2 import build_linked_module_0_2
from ailig.project_manifest_0_2 import validate_project_manifest_0_2
from ailig.validator import ValidationError, canonical_hash


HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def build_project_build_0_2(
    project: dict[str, Any], sources: Mapping[str, str]
) -> dict[str, Any]:
    project = validate_project_manifest_0_2(project)
    if list(sorted(sources)) != project["sources"] or any(
        not isinstance(source, str) for source in sources.values()
    ):
        raise ValidationError("$.sources", "source set differs from project manifest")
    interface, bodies, symbols = compile_g_module_set_0_2(
        sources,
        entry_module=project["entry_module"],
        entrypoint=project["entrypoint"],
    )
    source_map = build_g_module_set_source_map_0_2(
        sources, interface=interface, bodies=bodies, symbols=symbols
    )
    unsigned = {
        "schema": "ailig.project-build/0.2",
        "project": project,
        "sources": [
            {
                "path": path,
                "text": sources[path],
                "source_sha256": hashlib.sha256(sources[path].encode("utf-8")).hexdigest(),
            }
            for path in project["sources"]
        ],
        "interface": interface,
        "bodies": bodies,
        "symbols": symbols,
        "source_map": source_map,
        "read_only": True,
    }
    return validate_project_build_0_2(
        {**unsigned, "build_sha256": canonical_hash(unsigned)}
    )


def validate_project_build_0_2(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "project", "sources", "interface", "bodies", "symbols",
        "source_map", "read_only", "build_sha256",
    }:
        raise ValidationError("$", "invalid project build 0.2 fields")
    if value["schema"] != "ailig.project-build/0.2" or value["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported project build 0.2")
    project = validate_project_manifest_0_2(value["project"])
    if not isinstance(value["sources"], list):
        raise ValidationError("$.sources", "must be an array")
    sources: dict[str, str] = {}
    for index, source in enumerate(value["sources"]):
        path = f"$.sources[{index}]"
        if not isinstance(source, dict) or set(source) != {"path", "text", "source_sha256"}:
            raise ValidationError(path, "invalid build source")
        if not isinstance(source["path"], str) or not isinstance(source["text"], str):
            raise ValidationError(path, "source path and text must be strings")
        identity = hashlib.sha256(source["text"].encode("utf-8")).hexdigest()
        if source["source_sha256"] != identity:
            raise ValidationError(f"{path}.source_sha256", "source identity mismatch")
        if source["path"] in sources:
            raise ValidationError(f"{path}.path", "duplicate source")
        sources[source["path"]] = source["text"]
    if list(sources) != project["sources"]:
        raise ValidationError("$.sources", "source order differs from project manifest")
    try:
        interface, bodies, symbols = compile_g_module_set_0_2(
            sources,
            entry_module=project["entry_module"],
            entrypoint=project["entrypoint"],
        )
        source_map = build_g_module_set_source_map_0_2(
            sources, interface=interface, bodies=bodies, symbols=symbols
        )
    except (ValueError, ValidationError) as error:
        raise ValidationError("$.sources", f"module set does not compile: {error}") from error
    if (
        value["interface"] != interface
        or value["bodies"] != bodies
        or value["symbols"] != symbols
        or value["source_map"] != source_map
    ):
        raise ValidationError("$.interface", "build compilation members mismatch")
    identity = value["build_sha256"]
    if not isinstance(identity, str) or not HASH_RE.fullmatch(identity):
        raise ValidationError("$.build_sha256", "invalid build identity")
    unsigned = dict(value)
    del unsigned["build_sha256"]
    if identity != canonical_hash(unsigned):
        raise ValidationError("$.build_sha256", "build identity mismatch")
    return value


def execute_project_build_values_0_2(
    build: dict[str, Any], values: list[Any]
) -> dict[str, Any]:
    build = validate_project_build_0_2(build)
    return execute_compiled_project_values_0_2(build, values)


def execute_compiled_project_values_0_2(
    build: dict[str, Any], values: list[Any]
) -> dict[str, Any]:
    """Execute already-validated 0.2-compatible compiled project members."""
    project = build["project"]
    entrypoint = build["symbols"][f"{project['entry_module']}::{project['entrypoint']}"]
    body = build["bodies"][entrypoint]
    arguments = []
    for index, value in enumerate(values):
        if index < len(body["parameters"]):
            parameter = body["parameters"][index]
            name, identity = parameter["name"], parameter["type_sha256"]
        else:
            name, identity = f"extra-{index:03d}", "0" * 64
        arguments.append({"name": name, "type_sha256": identity, "value": value})
    linked = build_linked_module_0_2(
        build["interface"], build["bodies"], [entrypoint]
    )
    requirements = build_linked_execution_requirements_0_2(linked)
    requirement = next(
        item for item in requirements["entrypoints"] if item["name"] == entrypoint
    )
    limits = build_linked_execution_limits_0_2(
        requirement["call_depth"], requirement["operations"],
        requirement["trace_entries"], requirement["argument_bytes"],
        requirement["peak_live_value_bytes"],
    )
    return execute_linked_module_outcome_0_2(
        linked, entrypoint, arguments, limits
    )
