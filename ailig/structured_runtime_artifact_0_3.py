"""Source-free, store-free structured AILIG runtime artifact 0.3."""
from __future__ import annotations
import re
from typing import Any
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.validator import ValidationError,canonical_hash
HASH=re.compile(r"^[0-9a-f]{64}$")

def build_structured_runtime_artifact_0_3(build:dict[str,Any])->dict[str,Any]:
    if not isinstance(build,dict) or build.get("schema")!="ailig.structured-project-build/0.3":raise ValidationError("$","invalid structured project build")
    unsigned={"schema":"ailig.structured-runtime-artifact/0.3","manifest_sha256":build["manifest_sha256"],"source_name":build["source_map"]["source_name"],"source_sha256":build["source_sha256"],"entrypoint":build["entrypoint"],"limits":build["limits"],"linked":build["linked"],"source_map":build["source_map"],"read_only":True}
    return validate_structured_runtime_artifact_0_3({**unsigned,"artifact_sha256":canonical_hash(unsigned)})

def validate_structured_runtime_artifact_0_3(value:Any)->dict[str,Any]:
    fields={"schema","manifest_sha256","source_name","source_sha256","entrypoint","limits","linked","source_map","read_only","artifact_sha256"}
    if not isinstance(value,dict) or set(value)!=fields or value.get("schema")!="ailig.structured-runtime-artifact/0.3" or value.get("read_only") is not True:raise ValidationError("$","invalid structured runtime artifact fields")
    if any(not isinstance(value.get(field),str) or HASH.fullmatch(value[field]) is None for field in ("manifest_sha256","source_sha256")):raise ValidationError("$","invalid runtime provenance")
    linked=validate_structured_linked_module_0_3(value["linked"]);validate_structured_linked_execution_limits_0_3(value["limits"])
    if value["entrypoint"] not in linked["entrypoints"]:raise ValidationError("$.entrypoint","entrypoint is not exported")
    source_map=value["source_map"];expected_fields={"schema","source_name","source_sha256","module_sha256","linked_sha256","entries","read_only","source_map_sha256"}
    if not isinstance(source_map,dict) or set(source_map)!=expected_fields or source_map.get("schema")!="ailig.g-structured-source-map/0.3":raise ValidationError("$.source_map","invalid structured source map")
    name = source_map["source_name"]
    if (source_map["read_only"] is not True or not isinstance(name, str) or not name
            or "\\" in name or len(name.encode("utf-8")) > 4096):
        raise ValidationError("$.source_map", "invalid source map metadata")
    unsigned=dict(source_map);identity=unsigned.pop("source_map_sha256",None)
    if identity!=canonical_hash(unsigned) or (source_map["source_name"],source_map["source_sha256"],source_map["module_sha256"],source_map["linked_sha256"])!=(value["source_name"],value["source_sha256"],linked["interface"]["module_sha256"],linked["linked_sha256"]):raise ValidationError("$.source_map","source map provenance mismatch")
    expected={(body["function"],block["name"],"block",block["name"]) for body in linked["bodies"] for block in body["blocks"]}|{(body["function"],block["name"],"operation",operation["id"]) for body in linked["bodies"] for block in body["blocks"] for operation in block["operations"]}|{(body["function"],block["name"],"terminator",block["terminator"]["kind"]) for body in linked["bodies"] for block in body["blocks"]}
    entries = source_map["entries"]
    identifiers = ("function", "block", "kind", "identity")
    positions = ("line", "column", "end_column")
    fields = set(identifiers + positions)
    if not isinstance(entries, list) or len(entries) != len(expected):
        raise ValidationError("$.source_map.entries", "source map coverage mismatch")
    observed = set()
    for item in entries:
        if (not isinstance(item, dict) or set(item) != fields
                or any(not isinstance(item[key], str) for key in identifiers)
                or any(type(item[key]) is not int or not 0 < item[key] < 2**64 for key in positions)
                or item["end_column"] <= item["column"]):
            raise ValidationError("$.source_map.entries", "invalid source map entry")
        observed.add(tuple(item[key] for key in identifiers))
    if observed!=expected or len(entries)!=len(observed):raise ValidationError("$.source_map.entries","source map coverage mismatch")
    artifact_unsigned=dict(value);artifact_identity=artifact_unsigned.pop("artifact_sha256",None)
    if artifact_identity!=canonical_hash(artifact_unsigned):raise ValidationError("$.artifact_sha256","runtime artifact identity mismatch")
    return value

def execute_structured_runtime_artifact_0_3(artifact:Any,arguments:Any)->dict[str,Any]:
    artifact=validate_structured_runtime_artifact_0_3(artifact);return execute_structured_linked_module_outcome_0_3(artifact["linked"],artifact["entrypoint"],arguments,artifact["limits"])
