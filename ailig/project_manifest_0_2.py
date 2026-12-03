"""Canonical multi-source AILIG project manifest 0.2."""

from __future__ import annotations

import re
from typing import Any

from ailig.project_manifest_0_1 import ENTRYPOINT_RE, NAME_RE
from ailig.validator import ValidationError, canonical_hash


MODULE_RE = re.compile(r"^[a-z][a-z0-9._-]{0,95}$")
SEMVER_RE = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)


def _valid_semver(version: Any) -> bool:
    if not isinstance(version, str) or len(version) > 128:
        return False
    match = SEMVER_RE.fullmatch(version)
    if match is None:
        return False
    prerelease = match.group(4)
    return prerelease is None or all(
        not (part.isdigit() and len(part) > 1 and part.startswith("0"))
        for part in prerelease.split(".")
    )


def _valid_source(path: Any) -> bool:
    return (
        isinstance(path, str)
        and len(path) <= 512
        and path.endswith(".ailig")
        and "\\" not in path
        and not path.startswith("/")
        and all(part not in ("", ".", "..") for part in path.split("/"))
    )


def build_project_manifest_0_2(
    *, name: str, version: str, sources: list[str],
    entry_module: str, entrypoint: str = "main",
) -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.project/0.2",
        "name": name,
        "version": version,
        "language": "0.2",
        "profile": "pure",
        "sources": sources,
        "entry_module": entry_module,
        "entrypoint": entrypoint,
        "read_only": True,
    }
    return validate_project_manifest_0_2(
        {**unsigned, "project_sha256": canonical_hash(unsigned)}
    )


def validate_project_manifest_0_2(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "name", "version", "language", "profile", "sources",
        "entry_module", "entrypoint", "read_only", "project_sha256",
    }:
        raise ValidationError("$", "unexpected or missing project 0.2 fields")
    if (
        value["schema"] != "ailig.project/0.2"
        or value["language"] != "0.2"
        or value["profile"] != "pure"
        or value["read_only"] is not True
    ):
        raise ValidationError("$.schema", "unsupported project 0.2 contract")
    if not isinstance(value["name"], str) or not NAME_RE.fullmatch(value["name"]):
        raise ValidationError("$.name", "invalid project name")
    if not _valid_semver(value["version"]):
        raise ValidationError("$.version", "invalid semantic version")
    sources = value["sources"]
    if (
        not isinstance(sources, list)
        or not sources
        or len(sources) > 1024
        or sources != sorted(set(sources))
        or any(not _valid_source(path) for path in sources)
    ):
        raise ValidationError("$.sources", "sources must be safe, sorted and unique")
    if not isinstance(value["entry_module"], str) or not MODULE_RE.fullmatch(value["entry_module"]):
        raise ValidationError("$.entry_module", "invalid entry module")
    if not isinstance(value["entrypoint"], str) or not ENTRYPOINT_RE.fullmatch(value["entrypoint"]):
        raise ValidationError("$.entrypoint", "invalid entrypoint")
    identity = value["project_sha256"]
    if not isinstance(identity, str) or not re.fullmatch(r"[0-9a-f]{64}", identity):
        raise ValidationError("$.project_sha256", "invalid project identity")
    unsigned = dict(value)
    del unsigned["project_sha256"]
    if identity != canonical_hash(unsigned):
        raise ValidationError("$.project_sha256", "project identity mismatch")
    return value
