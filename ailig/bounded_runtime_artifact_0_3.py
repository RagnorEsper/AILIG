"""Source-free, store-free runtime artifacts for bounded AILIG 0.3."""
from __future__ import annotations

import re
from typing import Any

from ailig.bounded_execution_outcome_0_3 import execute_typed_function_body_outcome_0_3
from ailig.bounded_project_0_3 import validate_bounded_project_build_0_3
from ailig.typed_function_body_0_3 import validate_typed_function_body_0_3
from ailig.typed_module_0_3 import validate_typed_module_interface_0_3
from ailig.validator import ValidationError, canonical_hash

HASH = re.compile(r"^[0-9a-f]{64}$")


def build_bounded_runtime_artifact_0_3(build: dict[str, Any]) -> dict[str, Any]:
    build = validate_bounded_project_build_0_3(build); project = build["project"]
    unsigned = {
        "schema": "ailig.bounded-runtime-artifact/0.3",
        "project": {"name": project["name"], "version": project["version"], "project_sha256": project["project_sha256"]},
        "source_name": build["source"]["path"], "source_sha256": build["source"]["source_sha256"],
        "entrypoint": project["entrypoint"], "max_live_capacity_bytes": project["max_live_capacity_bytes"],
        "interface": build["interface"], "bodies": build["bodies"], "source_map": build["source_map"], "read_only": True,
    }
    return validate_bounded_runtime_artifact_0_3({**unsigned, "artifact_sha256": canonical_hash(unsigned)})


def validate_bounded_runtime_artifact_0_3(value: Any) -> dict[str, Any]:
    fields = {"schema", "project", "source_name", "source_sha256", "entrypoint", "max_live_capacity_bytes", "interface", "bodies", "source_map", "read_only", "artifact_sha256"}
    if not isinstance(value, dict) or set(value) != fields or value.get("schema") != "ailig.bounded-runtime-artifact/0.3" or value.get("read_only") is not True:
        raise ValidationError("$", "invalid bounded runtime artifact fields")
    project = value["project"]
    if not isinstance(project, dict) or set(project) != {"name", "version", "project_sha256"} or any(not isinstance(project.get(field), str) for field in project) or HASH.fullmatch(project["project_sha256"]) is None:
        raise ValidationError("$.project", "invalid project provenance")
    if not isinstance(value["source_name"], str) or not value["source_name"] or "\\" in value["source_name"] or not isinstance(value["source_sha256"], str) or HASH.fullmatch(value["source_sha256"]) is None:
        raise ValidationError("$.source_name", "invalid source provenance")
    if not isinstance(value["entrypoint"], str) or not value["entrypoint"]:
        raise ValidationError("$.entrypoint", "invalid entrypoint")
    limit = value["max_live_capacity_bytes"]
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0 or limit > 2**63 - 1:
        raise ValidationError("$.max_live_capacity_bytes", "invalid runtime limit")
    interface = validate_typed_module_interface_0_3(value["interface"]); bodies = value["bodies"]
    if not isinstance(bodies, dict) or not bodies or value["entrypoint"] not in bodies:
        raise ValidationError("$.bodies", "missing runtime bodies or entrypoint")
    declared = {item["name"] for item in interface["functions"]}
    if set(bodies) != declared:
        raise ValidationError("$.bodies", "runtime body inventory differs from interface")
    for name, body in bodies.items():
        validate_typed_function_body_0_3(body)
        if body["function"] != name or body["interface"] != interface:
            raise ValidationError("$.bodies", "body does not belong to runtime interface")
    source_map = value["source_map"]
    map_fields = {"schema", "source_name", "source_sha256", "module_sha256", "entries", "read_only", "source_map_sha256"}
    if not isinstance(source_map, dict) or set(source_map) != map_fields or source_map.get("schema") != "ailig.g-bounded-source-map/0.3" or source_map.get("read_only") is not True:
        raise ValidationError("$.source_map", "invalid source map")
    map_unsigned = dict(source_map); map_identity = map_unsigned.pop("source_map_sha256", None)
    if map_identity != canonical_hash(map_unsigned) or (source_map["source_name"], source_map["source_sha256"], source_map["module_sha256"]) != (value["source_name"], value["source_sha256"], interface["module_sha256"]):
        raise ValidationError("$.source_map", "source map provenance mismatch")
    entries = source_map["entries"]
    expected = {(name, operation["id"]) for name, body in bodies.items() for operation in body["operations"]}
    if not isinstance(entries, list) or any(not isinstance(item, dict) or set(item) != {"function", "operation", "line", "column", "end_column"} for item in entries):
        raise ValidationError("$.source_map.entries", "invalid source map entries")
    observed = {(item["function"], item["operation"]) for item in entries}
    if observed != expected or len(entries) != len(observed) or any(isinstance(item[field], bool) or not isinstance(item[field], int) or item[field] < 1 for item in entries for field in ("line", "column", "end_column")):
        raise ValidationError("$.source_map.entries", "source map coverage mismatch")
    unsigned = dict(value); identity = unsigned.pop("artifact_sha256", None)
    if not isinstance(identity, str) or HASH.fullmatch(identity) is None or identity != canonical_hash(unsigned):
        raise ValidationError("$.artifact_sha256", "runtime artifact identity mismatch")
    return value


def execute_bounded_runtime_artifact_0_3(artifact: dict[str, Any], arguments: Any) -> dict[str, Any]:
    artifact = validate_bounded_runtime_artifact_0_3(artifact)
    return execute_typed_function_body_outcome_0_3(artifact["bodies"][artifact["entrypoint"]], arguments, max_live_capacity_bytes=artifact["max_live_capacity_bytes"])

