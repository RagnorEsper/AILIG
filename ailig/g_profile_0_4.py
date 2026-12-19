"""Experimental four-profile source projection of effect-free value computation."""
import hashlib
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3, format_g_structured_0_3
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.structured_control_flow_0_3 import build_structured_function_body_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.memory_json_0_4 import equal
from ailig.validator import ValidationError, canonical_hash
from ailig.source_alias_0_4 import compact, valid_lines

PROFILES = ("pure", "hosted", "systems", "freestanding")


def split(source):
    if not isinstance(source,str) or len(source.encode("utf-8"))>1048576:
        raise ValidationError("$.source","profile source exceeds policy")
    if not valid_lines(source):
        raise ValidationError("$.source", "expected LF or CRLF statement boundaries")
    lines=source.splitlines(keepends=True)
    meaningful=[(i,line.strip()) for i,line in enumerate(lines) if line.strip() and not line.strip().startswith("#")]
    if len(meaningful)<3 or meaningful[0][1]!="ailig 0.4" or meaningful[2][1] not in {"profile "+p for p in PROFILES}:
        raise ValidationError("$.source","expected ailig 0.4 and an explicit supported profile")
    profile=meaningful[2][1][8:]
    for index,text in ((meaningful[0][0],"ailig 0.3"),(meaningful[2][0],"profile pure")):
        ending="\r\n" if lines[index].endswith("\r\n") else "\n"
        lines[index]=text+ending
    return "".join(lines),profile


def compile(source):
    body,profile=split(source)
    original,bodies,linked=compile_g_structured_0_3(body)
    if profile=="pure":return original,bodies,linked
    types=[build_language_type_descriptor_0_3(profile,t["type"]) for t in original["types"]]
    identities={old["type_sha256"]:new["type_sha256"] for old,new in zip(original["types"],types,strict=True)}
    def ports(value):
        if isinstance(value,dict):
            return {key:(identities[item] if key=="type_sha256" else item if key=="literal" else ports(item)) for key,item in value.items()}
        if isinstance(value,list):return [ports(item) for item in value]
        return value
    interface=build_typed_module_interface_0_3(original["module"],profile,sorted(types,key=lambda t:t["type_sha256"]),ports(original["functions"]))
    converted={name:build_structured_function_body_0_3(interface,name,b["entry_block"],ports(b["blocks"])) for name,b in bodies.items()}
    module=build_structured_linked_module_0_3(interface,converted,linked["entrypoints"])
    return interface,converted,module


def format(source):
    compile(source)
    body,profile=split(source)
    lines=format_g_structured_0_3(body).splitlines()
    lines[0]="ailig 0.4";lines[2]="profile "+profile
    formatted="\n".join(lines)+"\n"
    return compact(source) if len(formatted.encode("utf-8"))>1048576 else formatted


def source_map(source,name):
    interface,_,module=compile(source)
    body,profile=split(source)
    mapping=build_g_structured_source_map_0_3(body,name)
    mapping.pop("source_map_sha256")
    mapping.update(schema="ailig.g-profile-source-map/0.4",profile=profile,source_sha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),module_sha256=interface["module_sha256"],linked_sha256=module["linked_sha256"])
    return {**mapping,"source_map_sha256":canonical_hash(mapping)}


def validate_source_map(value,source):
    if not isinstance(value,dict) or not equal(source_map(source,value.get("source_name","")), value):
        raise ValidationError("$.source_map","profile source map mismatch")
    return value
