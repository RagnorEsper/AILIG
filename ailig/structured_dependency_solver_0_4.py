"""Deterministic SemVer dependency solver and transitive package lock 0.4."""
from __future__ import annotations
import re
from typing import Any
from ailig.memory_json_0_4 import equal
from ailig.validator import canonical_hash
IDENTIFIER=re.compile(r"^[a-z][a-z0-9._-]{0,95}$");VERSION=re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$");HASH=re.compile(r"^[0-9a-f]{64}$")
def _version(text:str)->tuple[int,int,int]:
 match=VERSION.fullmatch(text) if isinstance(text,str) else None
 if match is None:raise ValueError(f"invalid stable semantic version: {text}")
 return tuple(map(int,match.groups()))
def _constraint(text:str)->tuple[str,tuple[int,int,int]]:
 if not isinstance(text,str) or len(text)<2 or text[0] not in "=^":raise ValueError(f"invalid version constraint: {text}")
 return text[0],_version(text[1:])
def _matches(version:str,constraint:str)->bool:
 current=_version(version);kind,base=_constraint(constraint)
 if kind=="=":return current==base
 if base[0]>0:return current>=base and current<(base[0]+1,0,0)
 if base[1]>0:return current>=base and current<(0,base[1]+1,0)
 return current>=base and current<(0,0,base[2]+1)
def _requirements(value:Any)->list[dict[str,str]]:
 if not isinstance(value,list) or any(not isinstance(item,dict) or set(item)!={"name","constraint"} or not isinstance(item["name"],str) or IDENTIFIER.fullmatch(item["name"]) is None for item in value):raise ValueError("invalid dependency requirements")
 names=[item["name"] for item in value]
 if names!=sorted(set(names)):raise ValueError("dependency requirements must be unique and sorted")
 for item in value:_constraint(item["constraint"])
 return value
def build_structured_package_release_0_4(name:str,version:str,artifact_sha256:str,dependencies:list[dict[str,str]])->dict[str,Any]:
 if not isinstance(name,str) or IDENTIFIER.fullmatch(name) is None:raise ValueError("invalid package name")
 _version(version)
 if not isinstance(artifact_sha256,str) or HASH.fullmatch(artifact_sha256) is None:raise ValueError("invalid artifact identity")
 dependencies=_requirements(dependencies);unsigned={"schema":"ailig.structured-package-release/0.4","name":name,"version":version,"artifact_sha256":artifact_sha256,"dependencies":dependencies,"read_only":True};return {**unsigned,"release_sha256":canonical_hash(unsigned)}
def validate_structured_package_release_0_4(value:Any)->dict[str,Any]:
 if not isinstance(value,dict):raise ValueError("release must be object")
 expected=build_structured_package_release_0_4(value.get("name"),value.get("version"),value.get("artifact_sha256"),value.get("dependencies"))
 if not equal(expected, value):raise ValueError("structured package release mismatch")
 return value
def solve_structured_package_lock_0_4(root_manifest_sha256:str,requirements:list[dict[str,str]],releases:list[dict[str,Any]])->dict[str,Any]:
 if not isinstance(root_manifest_sha256,str) or HASH.fullmatch(root_manifest_sha256) is None:raise ValueError("invalid root manifest identity")
 requirements=_requirements(requirements)
 if not isinstance(releases,list):raise ValueError("release registry must be array")
 registry:dict[str,list[dict[str,Any]]]={}
 identities=set()
 for raw in releases:
  release=validate_structured_package_release_0_4(raw);identity=(release["name"],release["version"])
  if identity in identities:raise ValueError("duplicate package release")
  identities.add(identity);registry.setdefault(release["name"],[]).append(release)
 for values in registry.values():values.sort(key=lambda item:_version(item["version"]),reverse=True)
 cycles=[]
 def search(queue:list[tuple[str,str,list[str]]],selected:dict[str,dict[str,Any]],constraints:dict[str,list[str]]):
  if not queue:return selected,constraints
  name,constraint,path=queue[0];remaining=queue[1:]
  if name in path:cycles.append(" -> ".join([*path,name]));return None
  rules={key:list(value) for key,value in constraints.items()};rules[name]=sorted(set([*rules.get(name,[]),constraint]))
  if name in selected:
   return search(remaining,selected,rules) if all(_matches(selected[name]["version"],rule) for rule in rules[name]) else None
  candidates=[item for item in registry.get(name,[]) if all(_matches(item["version"],rule) for rule in rules[name])]
  for candidate in candidates:
   chosen=dict(selected);chosen[name]=candidate;pending=[(item["name"],item["constraint"],[*path,name]) for item in candidate["dependencies"]]
   result=search([*pending,*remaining],chosen,rules)
   if result is not None:return result
  return None
 initial=[(item["name"],item["constraint"],[]) for item in requirements];solution=search(initial,{}, {})
 if solution is None:
  if cycles:raise ValueError("dependency cycle: "+sorted(cycles)[0])
  raise ValueError("dependency conflict or unavailable release")
 selected,constraints=solution
 packages=[]
 for name in sorted(selected):
  release=selected[name];packages.append({"name":name,"version":release["version"],"release_sha256":release["release_sha256"],"artifact_sha256":release["artifact_sha256"],"dependencies":[item["name"] for item in release["dependencies"]],"constraints":constraints[name]})
 unsigned={"schema":"ailig.structured-package-lock/0.4","root_manifest_sha256":root_manifest_sha256,"requirements":requirements,"packages":packages,"offline":True,"read_only":True};return {**unsigned,"lock_sha256":canonical_hash(unsigned)}
def validate_structured_package_lock_0_4(value:Any,releases:list[dict[str,Any]])->dict[str,Any]:
 if not isinstance(value,dict):raise ValueError("lock must be object")
 expected=solve_structured_package_lock_0_4(value.get("root_manifest_sha256"),value.get("requirements"),releases)
 if not equal(expected, value):raise ValueError("transitive package lock mismatch")
 return value
def flatten_structured_package_lock_0_4(value:Any,releases:list[dict[str,Any]])->dict[str,Any]:
 value=validate_structured_package_lock_0_4(value,releases);unsigned={"schema":"ailig.structured-package-lock/0.3","root_manifest_sha256":value["root_manifest_sha256"],"dependencies":[{"name":item["name"],"artifact_sha256":item["artifact_sha256"]} for item in value["packages"]],"offline":True,"read_only":True};return {**unsigned,"lock_sha256":canonical_hash(unsigned)}
