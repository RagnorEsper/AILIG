"""Replay-validating source map for structured AILIG-G 0.3."""
from __future__ import annotations
import hashlib
from typing import Any
from ailig.g_structured_parser_0_3 import BLOCK, FUNCTION, LET, compile_g_structured_0_3
from ailig.memory_json_0_4 import equal
from ailig.validator import canonical_hash

def build_g_structured_source_map_0_3(source:str,source_name:str)->dict[str,Any]:
    if not isinstance(source_name,str) or not source_name or "\\" in source_name or len(source_name.encode("utf-8"))>4096: raise ValueError("source_name must be a normalized UTF-8 path")
    interface,bodies,linked=compile_g_structured_0_3(source);entries=[];function=None;block=None
    for line,raw in enumerate(source.splitlines(),1):
        text=raw.strip();header=FUNCTION.fullmatch(text);block_header=BLOCK.fullmatch(text)
        if header is not None: function=header.group(2);block=None;continue
        if block_header is not None: block=block_header.group(1);kind="block";identity=block
        elif function is not None and block is not None and (declaration:=LET.fullmatch(text)) is not None: kind="operation";identity=declaration.group(1)
        elif function is not None and block is not None and text.startswith(("return ","jump ","branch ")): kind="terminator";identity=text.split()[0]
        else:
            if text=="end": function=None;block=None
            continue
        entries.append({"function":function,"block":block,"kind":kind,"identity":identity,"line":line,"column":len(raw)-len(raw.lstrip())+1,"end_column":len(raw)+1})
    expected=[]
    for name,body in bodies.items():
        for item in body["blocks"]:
            expected.append((name,item["name"],"block",item["name"]));expected.extend((name,item["name"],"operation",op["id"]) for op in item["operations"]);expected.append((name,item["name"],"terminator",item["terminator"]["kind"]))
    observed=[(item["function"],item["block"],item["kind"],item["identity"]) for item in entries]
    if sorted(observed)!=sorted(expected) or len(observed)!=len(set(observed)): raise ValueError("structured source map coverage mismatch")
    unsigned={"schema":"ailig.g-structured-source-map/0.3","source_name":source_name,"source_sha256":hashlib.sha256(source.encode("utf-8")).hexdigest(),"module_sha256":interface["module_sha256"],"linked_sha256":linked["linked_sha256"],"entries":entries,"read_only":True}
    return {**unsigned,"source_map_sha256":canonical_hash(unsigned)}

def validate_g_structured_source_map_0_3(value:Any,source:str)->dict[str,Any]:
    if not isinstance(value,dict) or not equal(build_g_structured_source_map_0_3(source,value.get("source_name","")), value): raise ValueError("structured source map mismatch")
    return value
