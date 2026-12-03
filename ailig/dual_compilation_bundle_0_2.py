"""Atomic, hash-bound dual CIR compilation bundle."""

from __future__ import annotations

from typing import Any

from ailig.validator import (
    ValidationError,
    canonical_hash,
    validate_module,
    validate_source_map,
    validate_typed_function_body,
    validate_typed_module_interface,
)


def build_dual_compilation_bundle(
    legacy_module: dict[str, Any],
    typed_interface: dict[str, Any],
    typed_body: dict[str, Any],
    source_map: dict[str, Any],
) -> dict[str, Any]:
    manifest = {
        "schema": "ailig.dual-bundle-manifest/0.2",
        "legacy_module_sha256": canonical_hash(legacy_module),
        "typed_interface_sha256": canonical_hash(typed_interface),
        "typed_body_sha256": canonical_hash(typed_body),
        "source_map_sha256": canonical_hash(source_map),
    }
    return validate_dual_compilation_bundle(
        {
            "schema": "ailig.dual-compilation-bundle/0.2",
            "legacy_module": legacy_module,
            "typed_interface": typed_interface,
            "typed_body": typed_body,
            "source_map": source_map,
            "manifest": manifest,
            "bundle_sha256": canonical_hash(manifest),
        }
    )


def validate_dual_compilation_bundle(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema",
        "legacy_module",
        "typed_interface",
        "typed_body",
        "source_map",
        "manifest",
        "bundle_sha256",
    }:
        raise ValidationError("$", "invalid dual compilation bundle members")
    if value["schema"] != "ailig.dual-compilation-bundle/0.2":
        raise ValidationError("$.schema", "unsupported dual compilation bundle")
    legacy = validate_module(value["legacy_module"])
    interface = validate_typed_module_interface(value["typed_interface"])
    body = validate_typed_function_body(value["typed_body"])
    validate_source_map(value["source_map"], legacy)
    if interface["module"] != legacy["module"]:
        raise ValidationError("$.typed_interface.module", "dual module identity mismatch")
    if body["interface"] != interface:
        raise ValidationError("$.typed_body.interface", "typed interface binding mismatch")
    manifest = value["manifest"]
    expected_keys = {
        "schema",
        "legacy_module_sha256",
        "typed_interface_sha256",
        "typed_body_sha256",
        "source_map_sha256",
    }
    if not isinstance(manifest, dict) or set(manifest) != expected_keys:
        raise ValidationError("$.manifest", "invalid dual bundle manifest members")
    if manifest["schema"] != "ailig.dual-bundle-manifest/0.2":
        raise ValidationError("$.manifest.schema", "unsupported dual bundle manifest")
    expected = {
        "legacy_module_sha256": canonical_hash(legacy),
        "typed_interface_sha256": canonical_hash(interface),
        "typed_body_sha256": canonical_hash(body),
        "source_map_sha256": canonical_hash(value["source_map"]),
    }
    for name, identity in expected.items():
        if manifest[name] != identity:
            raise ValidationError(f"$.manifest.{name}", "dual artifact identity mismatch")
    if value["bundle_sha256"] != canonical_hash(manifest):
        raise ValidationError("$.bundle_sha256", "dual bundle identity mismatch")
    return value
