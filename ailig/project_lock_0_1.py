"""Reproducible dependency lockfile for AILIG projects."""

from __future__ import annotations

import re
from typing import Any

from ailig.project_build_0_2 import validate_project_build_0_2
from ailig.project_manifest_0_1 import NAME_RE
from ailig.project_manifest_0_2 import _valid_semver
from ailig.project_manifest_0_3 import validate_project_manifest_0_3
from ailig.validator import ValidationError, canonical_hash

HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def _core(version: str) -> tuple[int, int, int] | None:
    if not _valid_semver(version) or "-" in version or "+" in version:
        return None
    return tuple(map(int, version.split(".")))  # type: ignore[return-value]


def requirement_matches(requirement: str, version: str) -> bool:
    candidate = _core(version)
    requested = _core(requirement[1:]) if requirement[:1] in ("=", "^") else None
    if candidate is None or requested is None:
        return False
    if requirement.startswith("="):
        return candidate == requested
    major, minor, patch = requested
    upper = (major + 1, 0, 0) if major else ((0, minor + 1, 0) if minor else (0, 0, patch + 1))
    return requested <= candidate < upper


def validate_project_lock_0_1(value: Any, project: dict[str, Any] | None = None) -> dict[str, Any]:
    fields = {"schema", "project_sha256", "dependencies", "read_only", "lock_sha256"}
    if not isinstance(value, dict) or set(value) != fields or value.get("schema") != "ailig.project-lock/0.1" or value.get("read_only") is not True:
        raise ValidationError("$", "invalid project lock fields")
    if not isinstance(value["project_sha256"], str) or HASH_RE.fullmatch(value["project_sha256"]) is None:
        raise ValidationError("$.project_sha256", "invalid project identity")
    dependencies = value["dependencies"]
    if not isinstance(dependencies, list) or len(dependencies) > 256:
        raise ValidationError("$.dependencies", "invalid locked dependencies")
    names: list[str] = []
    for index, dependency in enumerate(dependencies):
        if not isinstance(dependency, dict) or set(dependency) != {"name", "version", "build_sha256"} or not isinstance(dependency.get("name"), str) or NAME_RE.fullmatch(dependency["name"]) is None or not _valid_semver(dependency.get("version")) or not isinstance(dependency.get("build_sha256"), str) or HASH_RE.fullmatch(dependency["build_sha256"]) is None:
            raise ValidationError(f"$.dependencies[{index}]", "invalid locked dependency")
        names.append(dependency.get("name"))
    if names != sorted(set(names)):
        raise ValidationError("$.dependencies", "locked dependencies must be unique and sorted")
    unsigned = dict(value)
    identity = unsigned.pop("lock_sha256", None)
    if not isinstance(identity, str) or HASH_RE.fullmatch(identity) is None or identity != canonical_hash(unsigned):
        raise ValidationError("$.lock_sha256", "lock identity mismatch")
    if project is not None:
        validate_project_manifest_0_3(project)
        if value["project_sha256"] != project["project_sha256"] or [item["name"] for item in dependencies] != [item["name"] for item in project["dependencies"]]:
            raise ValidationError("$.project_sha256", "lock does not match project")
        for requirement, locked in zip(project["dependencies"], dependencies, strict=True):
            if not requirement_matches(requirement["requirement"], locked["version"]):
                raise ValidationError("$.dependencies", "locked version violates requirement")
    return value


def build_project_lock_0_1(project: dict[str, Any], builds: list[dict[str, Any]]) -> dict[str, Any]:
    validate_project_manifest_0_3(project)
    candidates: dict[str, list[dict[str, Any]]] = {}
    for build in builds:
        if build.get("schema") == "ailig.project-build/0.2":
            validate_project_build_0_2(build)
        elif build.get("schema") == "ailig.project-build/0.3":
            from ailig.project_build_0_3 import validate_project_build_0_3
            validate_project_build_0_3(build)
        elif build.get("schema") == "ailig.project-build/0.4":
            from ailig.project_build_0_4 import validate_project_build_0_4
            validate_project_build_0_4(build)
        else:
            raise ValidationError("$.builds", "unsupported dependency build schema")
        candidates.setdefault(build["project"]["name"], []).append(build)
    locked = []
    for dependency in project["dependencies"]:
        matches = [build for build in candidates.get(dependency["name"], []) if requirement_matches(dependency["requirement"], build["project"]["version"])]
        if not matches:
            raise ValueError(f"dependency {dependency['name']} has no matching installed build")
        matches.sort(key=lambda build: (_core(build["project"]["version"]), build["build_sha256"]))
        selected_version = matches[-1]["project"]["version"]
        same_version = [build for build in matches if build["project"]["version"] == selected_version]
        if len(same_version) != 1:
            raise ValueError(f"dependency {dependency['name']} has ambiguous builds for {selected_version}")
        selected = same_version[0]
        locked.append({"name": dependency["name"], "version": selected_version, "build_sha256": selected["build_sha256"]})
    lock = {"schema": "ailig.project-lock/0.1", "project_sha256": project["project_sha256"], "dependencies": locked, "read_only": True}
    lock["lock_sha256"] = canonical_hash(lock)
    return validate_project_lock_0_1(lock, project)
