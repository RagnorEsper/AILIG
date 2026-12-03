"""Portable AILIG build with exact locked dependency builds."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Mapping

from ailig.g_module_set_0_2 import build_g_module_set_source_map_0_2, compile_g_module_set_0_2
from ailig.project_build_0_2 import execute_compiled_project_values_0_2, validate_project_build_0_2
from ailig.project_lock_0_1 import validate_project_lock_0_1
from ailig.project_manifest_0_3 import validate_project_manifest_0_3
from ailig.validator import ValidationError, canonical_hash

HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def _combined_sources(project: dict[str, Any], sources: Mapping[str, str], dependencies: list[dict[str, Any]]) -> dict[str, str]:
    if list(sorted(sources)) != project["sources"] or any(path.startswith("deps/") for path in sources):
        raise ValidationError("$.sources", "local source set differs or uses reserved deps prefix")
    combined = dict(sources)
    for build in dependencies:
        name = build["project"]["name"]
        for source in build["sources"]:
            combined[f"deps/{name}/{source['path']}"] = source["text"]
    return dict(sorted(combined.items()))


def build_project_build_0_3(project: dict[str, Any], lock: dict[str, Any], sources: Mapping[str, str], dependencies: list[dict[str, Any]]) -> dict[str, Any]:
    project = validate_project_manifest_0_3(project)
    lock = validate_project_lock_0_1(lock, project)
    if len(dependencies) != len(lock["dependencies"]):
        raise ValidationError("$.dependencies", "dependency build count differs from lock")
    for locked, build in zip(lock["dependencies"], dependencies, strict=True):
        validate_project_build_0_2(build)
        if (build["project"]["name"], build["project"]["version"], build["build_sha256"]) != (locked["name"], locked["version"], locked["build_sha256"]):
            raise ValidationError("$.dependencies", "dependency build differs from lock")
    combined = _combined_sources(project, sources, dependencies)
    interface, bodies, symbols = compile_g_module_set_0_2(combined, entry_module=project["entry_module"], entrypoint=project["entrypoint"])
    source_map = build_g_module_set_source_map_0_2(combined, interface=interface, bodies=bodies, symbols=symbols)
    unsigned = {
        "schema": "ailig.project-build/0.3", "project": project, "lock": lock,
        "sources": [{"path": path, "text": sources[path], "source_sha256": hashlib.sha256(sources[path].encode()).hexdigest()} for path in project["sources"]],
        "dependencies": dependencies, "interface": interface, "bodies": bodies,
        "symbols": symbols, "source_map": source_map, "read_only": True,
    }
    return validate_project_build_0_3({**unsigned, "build_sha256": canonical_hash(unsigned)})


def validate_project_build_0_3(value: Any) -> dict[str, Any]:
    fields = {"schema", "project", "lock", "sources", "dependencies", "interface", "bodies", "symbols", "source_map", "read_only", "build_sha256"}
    if not isinstance(value, dict) or set(value) != fields or value.get("schema") != "ailig.project-build/0.3" or value.get("read_only") is not True:
        raise ValidationError("$", "invalid project build 0.3 fields")
    project = validate_project_manifest_0_3(value["project"])
    lock = validate_project_lock_0_1(value["lock"], project)
    sources: dict[str, str] = {}
    if not isinstance(value["sources"], list):
        raise ValidationError("$.sources", "must be an array")
    for index, source in enumerate(value["sources"]):
        if not isinstance(source, dict) or set(source) != {"path", "text", "source_sha256"} or not isinstance(source["path"], str) or not isinstance(source["text"], str) or source["source_sha256"] != hashlib.sha256(source["text"].encode()).hexdigest() or source["path"] in sources:
            raise ValidationError(f"$.sources[{index}]", "invalid local source")
        sources[source["path"]] = source["text"]
    dependencies = value["dependencies"]
    if not isinstance(dependencies, list) or len(dependencies) != len(lock["dependencies"]):
        raise ValidationError("$.dependencies", "invalid dependency builds")
    for locked, build in zip(lock["dependencies"], dependencies, strict=True):
        validate_project_build_0_2(build)
        if (build["project"]["name"], build["project"]["version"], build["build_sha256"]) != (locked["name"], locked["version"], locked["build_sha256"]):
            raise ValidationError("$.dependencies", "dependency build differs from lock")
    combined = _combined_sources(project, sources, dependencies)
    try:
        interface, bodies, symbols = compile_g_module_set_0_2(combined, entry_module=project["entry_module"], entrypoint=project["entrypoint"])
        source_map = build_g_module_set_source_map_0_2(combined, interface=interface, bodies=bodies, symbols=symbols)
    except (ValueError, ValidationError) as error:
        raise ValidationError("$.dependencies", f"locked module set does not compile: {error}") from error
    if (value["interface"], value["bodies"], value["symbols"], value["source_map"]) != (interface, bodies, symbols, source_map):
        raise ValidationError("$.interface", "build compilation members mismatch")
    identity = value["build_sha256"]
    unsigned = dict(value); unsigned.pop("build_sha256", None)
    if not isinstance(identity, str) or HASH_RE.fullmatch(identity) is None or identity != canonical_hash(unsigned):
        raise ValidationError("$.build_sha256", "build identity mismatch")
    return value


def execute_project_build_values_0_3(build: dict[str, Any], values: list[Any]) -> dict[str, Any]:
    return execute_compiled_project_values_0_2(validate_project_build_0_3(build), values)
