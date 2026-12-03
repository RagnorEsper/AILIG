"""Canonical transitive package graph and portable AILIG build 0.4."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Mapping

from ailig.g_module_set_0_2 import build_g_module_set_source_map_0_2, compile_g_module_set_0_2
from ailig.project_build_0_2 import execute_compiled_project_values_0_2, validate_project_build_0_2
from ailig.project_build_0_3 import validate_project_build_0_3
from ailig.project_lock_0_1 import validate_project_lock_0_1
from ailig.project_manifest_0_3 import validate_project_manifest_0_3
from ailig.validator import ValidationError, canonical_hash

HASH_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_PACKAGES = 256
MAX_DEPTH = 32


def _children(build: dict[str, Any]) -> list[dict[str, Any]]:
    return [] if build["schema"] == "ailig.project-build/0.2" else build["dependencies"]


def _validate_supported_build(build: Any, depth: int) -> dict[str, Any]:
    if depth > MAX_DEPTH:
        raise ValidationError("$.dependencies", "dependency graph exceeds maximum depth")
    if not isinstance(build, dict):
        raise ValidationError("$.dependencies", "dependency build must be an object")
    if build.get("schema") == "ailig.project-build/0.2":
        return validate_project_build_0_2(build)
    if build.get("schema") == "ailig.project-build/0.3":
        return validate_project_build_0_3(build)
    if build.get("schema") == "ailig.project-build/0.4":
        return _validate_project_build_0_4(build, depth)
    raise ValidationError("$.dependencies", "unsupported dependency build schema")


def _inventory(root_name: str, dependencies: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    seen: dict[str, tuple[str, dict[str, Any], bool]] = {}

    def visit(build: dict[str, Any], stack: tuple[str, ...], direct: bool, depth: int) -> None:
        _validate_supported_build(build, depth)
        name, identity = build["project"]["name"], build["build_sha256"]
        if name == root_name or name in stack:
            raise ValidationError("$.dependencies", f"dependency cycle through {name}")
        previous = seen.get(name)
        if previous is not None:
            if previous[0] != identity:
                raise ValidationError("$.dependencies", f"conflicting builds for package {name}")
            if direct and not previous[2]:
                seen[name] = (identity, previous[1], True)
            return
        if len(seen) >= MAX_PACKAGES:
            raise ValidationError("$.dependencies", "dependency graph exceeds package limit")
        seen[name] = (identity, build, direct)
        for child in _children(build):
            visit(child, stack + (name,), False, depth + 1)

    for dependency in dependencies:
        visit(dependency, (), True, 1)
    packages = [
        {
            "name": name, "version": build["project"]["version"],
            "build_sha256": identity, "direct": direct,
            "dependencies": sorted(child["project"]["name"] for child in _children(build)),
        }
        for name, (identity, build, direct) in sorted(seen.items())
    ]
    return packages, {name: identity for name, (identity, _, _) in sorted(seen.items())}


def _combined_sources(project: dict[str, Any], sources: Mapping[str, str], dependencies: list[dict[str, Any]], package_hashes: dict[str, str]) -> dict[str, str]:
    if list(sorted(sources)) != project["sources"] or any(path.startswith("deps/") for path in sources):
        raise ValidationError("$.sources", "local source set differs or uses reserved deps prefix")
    combined = dict(sources)
    emitted: set[str] = set()

    def emit(build: dict[str, Any]) -> None:
        name = build["project"]["name"]
        if name in emitted:
            return
        if package_hashes.get(name) != build["build_sha256"]:
            raise ValidationError("$.dependencies", "package inventory identity mismatch")
        emitted.add(name)
        for source in build["sources"]:
            path = f"deps/{name}/{source['path']}"
            if path in combined:
                raise ValidationError("$.dependencies", "dependency source path collision")
            combined[path] = source["text"]
        for child in _children(build):
            emit(child)

    for dependency in dependencies:
        emit(dependency)
    return dict(sorted(combined.items()))


def build_project_build_0_4(project: dict[str, Any], lock: dict[str, Any], sources: Mapping[str, str], dependencies: list[dict[str, Any]]) -> dict[str, Any]:
    project = validate_project_manifest_0_3(project)
    lock = validate_project_lock_0_1(lock, project)
    if len(dependencies) != len(lock["dependencies"]):
        raise ValidationError("$.dependencies", "direct dependency count differs from lock")
    for locked, build in zip(lock["dependencies"], dependencies, strict=True):
        _validate_supported_build(build, 1)
        if (build["project"]["name"], build["project"]["version"], build["build_sha256"]) != (locked["name"], locked["version"], locked["build_sha256"]):
            raise ValidationError("$.dependencies", "direct dependency differs from lock")
    packages, hashes = _inventory(project["name"], dependencies)
    combined = _combined_sources(project, sources, dependencies, hashes)
    interface, bodies, symbols = compile_g_module_set_0_2(combined, entry_module=project["entry_module"], entrypoint=project["entrypoint"])
    source_map = build_g_module_set_source_map_0_2(combined, interface=interface, bodies=bodies, symbols=symbols)
    unsigned = {
        "schema": "ailig.project-build/0.4", "project": project, "lock": lock,
        "sources": [{"path": path, "text": sources[path], "source_sha256": hashlib.sha256(sources[path].encode()).hexdigest()} for path in project["sources"]],
        "dependencies": dependencies, "packages": packages, "interface": interface,
        "bodies": bodies, "symbols": symbols, "source_map": source_map, "read_only": True,
    }
    return validate_project_build_0_4({**unsigned, "build_sha256": canonical_hash(unsigned)})


def _validate_project_build_0_4(value: Any, depth: int) -> dict[str, Any]:
    fields = {"schema", "project", "lock", "sources", "dependencies", "packages", "interface", "bodies", "symbols", "source_map", "read_only", "build_sha256"}
    if not isinstance(value, dict) or set(value) != fields or value.get("schema") != "ailig.project-build/0.4" or value.get("read_only") is not True:
        raise ValidationError("$", "invalid project build 0.4 fields")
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
        raise ValidationError("$.dependencies", "invalid direct dependencies")
    for locked, build in zip(lock["dependencies"], dependencies, strict=True):
        _validate_supported_build(build, depth + 1)
        if (build["project"]["name"], build["project"]["version"], build["build_sha256"]) != (locked["name"], locked["version"], locked["build_sha256"]):
            raise ValidationError("$.dependencies", "direct dependency differs from lock")
    packages, hashes = _inventory(project["name"], dependencies)
    if value["packages"] != packages:
        raise ValidationError("$.packages", "package inventory mismatch")
    combined = _combined_sources(project, sources, dependencies, hashes)
    try:
        interface, bodies, symbols = compile_g_module_set_0_2(combined, entry_module=project["entry_module"], entrypoint=project["entrypoint"])
        source_map = build_g_module_set_source_map_0_2(combined, interface=interface, bodies=bodies, symbols=symbols)
    except (ValueError, ValidationError) as error:
        raise ValidationError("$.dependencies", f"transitive module set does not compile: {error}") from error
    if (value["interface"], value["bodies"], value["symbols"], value["source_map"]) != (interface, bodies, symbols, source_map):
        raise ValidationError("$.interface", "build compilation members mismatch")
    unsigned = dict(value); identity = unsigned.pop("build_sha256", None)
    if not isinstance(identity, str) or HASH_RE.fullmatch(identity) is None or identity != canonical_hash(unsigned):
        raise ValidationError("$.build_sha256", "build identity mismatch")
    return value


def validate_project_build_0_4(value: Any) -> dict[str, Any]:
    return _validate_project_build_0_4(value, 0)


def execute_project_build_values_0_4(build: dict[str, Any], values: list[Any]) -> dict[str, Any]:
    return execute_compiled_project_values_0_2(validate_project_build_0_4(build), values)
