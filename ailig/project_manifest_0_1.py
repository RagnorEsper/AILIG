"""Canonical AILIG project manifest 0.1."""

from __future__ import annotations

import re
from typing import Any

from ailig.validator import ValidationError, canonical_hash


NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
ENTRYPOINT_RE = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")


def build_project_manifest_0_1(*, name: str, entry: str = "src/main.ailig", entrypoint: str = "main") -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.project/0.1",
        "name": name,
        "language": "0.2",
        "profile": "pure",
        "entry": entry,
        "entrypoint": entrypoint,
        "read_only": True,
    }
    return validate_project_manifest_0_1(
        {**unsigned, "project_sha256": canonical_hash(unsigned)}
    )


def validate_project_manifest_0_1(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError("$", "must be an object")
    expected = {
        "schema", "name", "language", "profile", "entry", "entrypoint",
        "read_only", "project_sha256",
    }
    if set(value) != expected:
        raise ValidationError("$", "unexpected or missing project manifest fields")
    if value["schema"] != "ailig.project/0.1" or value["language"] != "0.2":
        raise ValidationError("$.schema", "unsupported project contract")
    if value["profile"] != "pure" or value["read_only"] is not True:
        raise ValidationError("$.profile", "project must be pure and read-only")
    if not isinstance(value["name"], str) or not NAME_RE.fullmatch(value["name"]):
        raise ValidationError("$.name", "invalid project name")
    if not isinstance(value["entrypoint"], str) or not ENTRYPOINT_RE.fullmatch(value["entrypoint"]):
        raise ValidationError("$.entrypoint", "invalid entrypoint")
    entry = value["entry"]
    if (
        not isinstance(entry, str) or not entry.endswith(".ailig") or "\\" in entry
        or entry.startswith("/") or any(part in ("", ".", "..") for part in entry.split("/"))
    ):
        raise ValidationError("$.entry", "entry must be a safe relative AILIG path")
    identity = value["project_sha256"]
    if not isinstance(identity, str) or not re.fullmatch(r"[0-9a-f]{64}", identity):
        raise ValidationError("$.project_sha256", "invalid project identity")
    unsigned = dict(value)
    del unsigned["project_sha256"]
    if identity != canonical_hash(unsigned):
        raise ValidationError("$.project_sha256", "project identity mismatch")
    return value
