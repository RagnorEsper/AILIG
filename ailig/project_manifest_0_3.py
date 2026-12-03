"""AILIG project manifest with deterministic package requirements."""

from __future__ import annotations

import re
from typing import Any

from ailig.project_manifest_0_1 import ENTRYPOINT_RE, NAME_RE
from ailig.project_manifest_0_2 import MODULE_RE, _valid_semver, _valid_source
from ailig.validator import ValidationError, canonical_hash

REQUIREMENT_RE = re.compile(r"^(?:=|\^)(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def build_project_manifest_0_3(
    *, name: str, version: str, sources: list[str], entry_module: str,
    dependencies: list[dict[str, str]], entrypoint: str = "main",
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.project/0.3", "name": name, "version": version,
        "language": "0.2", "profile": "pure", "sources": sources,
        "entry_module": entry_module, "entrypoint": entrypoint,
        "dependencies": dependencies, "read_only": True,
    }
    return validate_project_manifest_0_3({**unsigned, "project_sha256": canonical_hash(unsigned)})


def validate_project_manifest_0_3(value: Any) -> dict[str, Any]:
    fields = {"schema", "name", "version", "language", "profile", "sources", "entry_module", "entrypoint", "dependencies", "read_only", "project_sha256"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValidationError("$", "unexpected or missing project 0.3 fields")
    if value["schema"] != "ailig.project/0.3" or value["language"] != "0.2" or value["profile"] != "pure" or value["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported project 0.3 contract")
    if not isinstance(value["name"], str) or not NAME_RE.fullmatch(value["name"]) or not _valid_semver(value["version"]):
        raise ValidationError("$.name", "invalid project name or version")
    sources = value["sources"]
    if not isinstance(sources, list) or not sources or len(sources) > 1024 or sources != sorted(set(sources)) or any(not _valid_source(path) for path in sources):
        raise ValidationError("$.sources", "sources must be safe, sorted and unique")
    if not isinstance(value["entry_module"], str) or not MODULE_RE.fullmatch(value["entry_module"]) or not isinstance(value["entrypoint"], str) or not ENTRYPOINT_RE.fullmatch(value["entrypoint"]):
        raise ValidationError("$.entry_module", "invalid entry module or entrypoint")
    dependencies = value["dependencies"]
    if not isinstance(dependencies, list) or len(dependencies) > 256:
        raise ValidationError("$.dependencies", "invalid dependency list")
    names: list[str] = []
    for index, dependency in enumerate(dependencies):
        if not isinstance(dependency, dict) or set(dependency) != {"name", "requirement"}:
            raise ValidationError(f"$.dependencies[{index}]", "invalid dependency fields")
        if not isinstance(dependency["name"], str) or not NAME_RE.fullmatch(dependency["name"]) or dependency["name"] == value["name"]:
            raise ValidationError(f"$.dependencies[{index}].name", "invalid dependency name")
        if not isinstance(dependency["requirement"], str) or REQUIREMENT_RE.fullmatch(dependency["requirement"]) is None:
            raise ValidationError(f"$.dependencies[{index}].requirement", "unsupported version requirement")
        names.append(dependency["name"])
    if names != sorted(set(names)):
        raise ValidationError("$.dependencies", "dependencies must be unique and sorted")
    identity = value["project_sha256"]
    unsigned = dict(value)
    unsigned.pop("project_sha256", None)
    if not isinstance(identity, str) or re.fullmatch(r"[0-9a-f]{64}", identity) is None or identity != canonical_hash(unsigned):
        raise ValidationError("$.project_sha256", "project identity mismatch")
    return value
