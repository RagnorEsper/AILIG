"""Typed, lock-fed multi-package linker for structured AILIG-G 0.3."""
from __future__ import annotations
import hashlib,re
from copy import deepcopy
from typing import Any
from ailig.g_bounded_parser_0_3 import FUNCTION,PARAMETER,parse_bounded_type_0_3
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.structured_control_flow_0_3 import validate_structured_function_body_0_3
from ailig.structured_linked_module_0_3 import build_structured_linked_module_0_3
from ailig.structured_package_store_0_3 import validate_structured_package_lock_0_3
from ailig.typed_module_0_3 import build_typed_module_interface_0_3
from ailig.validator import canonical_hash

IMPORT=re.compile(r"import ([a-z][a-z0-9._-]{0,95})\.([a-z][a-z0-9._-]{0,95})\((.*)\) -> (bool|u64|bytes<[0-9]+>|string<[0-9]+>)")
def _type_text(node:dict[str,Any])->str:
 if node.get("kind")=="primitive" and node.get("name") in {"bool","u64"}:return node["name"]
 if node.get("kind")=="bytes":return f'bytes<{node["max_bytes"]}>'
 if node.get("kind")=="string":return f'string<{node["max_utf8_bytes"]}>'
 raise ValueError("imported signature uses unsupported source type")
def _default(kind:str)->str:return "false" if kind=="bool" else ("0" if kind=="u64" else ('bytes""' if kind.startswith("bytes<") else '""'))
def _sections(source:str)->tuple[list[str],list[tuple[str,list[str]]]]:
 lines=source.splitlines();preamble=lines[:3];sections=[];index=3
 while index<len(lines):
  if not lines[index].strip():index+=1;continue
  header=lines[index].strip();match=FUNCTION.fullmatch(header)
  if match is None:raise ValueError(f"unexpected root declaration: {header}")
  end=index+1
  while end<len(lines) and lines[end].strip()!="end":end+=1
  if end==len(lines):raise ValueError("root function has no end")
  sections.append((match.group(2),lines[index:end+1]));index=end+1
 return preamble,sections

def link_g_structured_packages_0_3(source:str,lock:Any,resolved:dict[str,dict[str,Any]])->dict[str,Any]:
 lock=validate_structured_package_lock_0_3(lock);expected={item["name"] for item in lock["dependencies"]}
 if set(resolved)!=expected:raise ValueError("resolved package inventory differs from lock")
 for item in lock["dependencies"]:
  if resolved[item["name"]].get("artifact_sha256")!=item["artifact_sha256"]:raise ValueError("resolved package identity differs from lock")
 raw_lines=source.splitlines();imports=[];kept=[]
 for number,line in enumerate(raw_lines,1):
  text=line.strip();match=IMPORT.fullmatch(text)
  if match is None:kept.append(line);continue
  package,function,raw_parameters,result=match.groups()
  if package not in resolved:raise ValueError(f"import package is not locked: {package}")
  imports.append((number,package,function,raw_parameters,result))
 if not imports:raise ValueError("multi-package source has no imports")
 clean_source="\n".join(kept)+("\n" if source.endswith("\n") else "")
 preamble,root_sections=_sections(clean_source);stub_sections=[];dependency_functions={}
 imported_symbols=set()
 for _,package,function,raw_parameters,result in imports:
  symbol=f"{package}.{function}";imported_symbols.add(symbol);artifact=resolved[package];linked=artifact["linked"]
  if function not in linked["entrypoints"]:raise ValueError(f"import is not exported: {symbol}")
  declaration=next(item for item in linked["interface"]["functions"] if item["name"]==function);types={item["type_sha256"]:item["type"] for item in linked["interface"]["types"]};signature=types[declaration["type_sha256"]]
  declared_parameters=[parse_bounded_type_0_3(PARAMETER.fullmatch(raw.strip()).group(2),1) for raw in raw_parameters.split(",") if raw.strip()]
  if declared_parameters!=signature["parameters"] or parse_bounded_type_0_3(result,1)!=signature["result"]:raise ValueError(f"import signature mismatch: {symbol}")
 for package,artifact in resolved.items():
  linked=artifact["linked"];types={item["type_sha256"]:item["type"] for item in linked["interface"]["types"]}
  for body in linked["bodies"]:
   qualified=f'{package}.{body["function"]}';entry=next(block for block in body["blocks"] if block["name"]==body["entry_block"]);parameters=", ".join(f'{item["name"]}:{_type_text(types[item["type_sha256"]])}' for item in entry["parameters"]);declaration=next(item for item in linked["interface"]["functions"] if item["name"]==body["function"]);signature=types[declaration["type_sha256"]];result=_type_text(signature["result"])
   stub_sections.append((qualified,[f"fn {qualified}({parameters}) -> {result}",f"  block entry({parameters})",f"    let linked-default:{result} = {_default(result)}","    return linked-default","end"]));dependency_functions[(package,body["function"])]=body
 all_sections=root_sections+stub_sections
 names=[name for name,_ in all_sections]
 if len(names)!=len(set(names)):raise ValueError("imported symbol collides with root function")
 generated="\n".join([*preamble,*[line for _,section in sorted(all_sections) for line in section]])+"\n"
 interface,bodies,_=compile_g_structured_0_3(generated)
 descriptors={item["type_sha256"]:item for item in interface["types"]}
 for artifact in resolved.values():
  for descriptor in artifact["linked"]["interface"]["types"]:descriptors[descriptor["type_sha256"]]=descriptor
 expanded=build_typed_module_interface_0_3(interface["module"],"pure",sorted(descriptors.values(),key=lambda item:item["type_sha256"]),interface["functions"])
 def rebind(body:dict[str,Any],name:str,package:str|None)->dict[str,Any]:
  value=deepcopy(body);value["interface"]=expanded;value["function"]=name
  if package is not None:
   for block in value["blocks"]:
    for operation in block["operations"]:
     if operation["op"]=="call.pure":operation["callee"]=f'{package}.{operation["callee"]}'
     elif operation["op"]=="call.table":
      operation["callees"]=[f"{package}.{callee}" for callee in operation["callees"]]
  unsigned={key:member for key,member in value.items() if key!="body_sha256"};value["body_sha256"]=canonical_hash(unsigned);return validate_structured_function_body_0_3(value)
 root_names={name for name,_ in root_sections}
 for name in sorted(root_names):
  for block in bodies[name]["blocks"]:
   for operation in block["operations"]:
    calls=[operation["callee"]] if operation["op"]=="call.pure" else operation.get("callees",[])
    for callee in calls:
     if callee not in root_names and callee not in imported_symbols:
      raise ValueError(f"undeclared package call: {callee}")
 final_bodies={name:rebind(body,name,None) for name,body in bodies.items() if name in root_names}
 for (package,function),body in dependency_functions.items():final_bodies[f"{package}.{function}"]=rebind(body,f"{package}.{function}",package)
 root_exports=[item["name"] for item in expanded["functions"] if item["export"] and item["name"] in root_names];linked=build_structured_linked_module_0_3(expanded,final_bodies,root_exports)
 bindings=[{"package":package,"function":function,"symbol":f"{package}.{function}","artifact_sha256":resolved[package]["artifact_sha256"],"line":line} for line,package,function,_,_ in imports]
 unsigned={"schema":"ailig.structured-package-link/0.3","source_sha256":hashlib.sha256(source.encode()).hexdigest(),"lock_sha256":lock["lock_sha256"],"imports":bindings,"linked":linked,"read_only":True};return {**unsigned,"link_sha256":canonical_hash(unsigned)}
