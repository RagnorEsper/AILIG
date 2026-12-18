"""Offline content-addressed package store and lock for structured AILIG 0.3."""
from __future__ import annotations
import json,os,tempfile
from pathlib import Path
from typing import Any
from ailig.memory_json_0_4 import equal
from ailig.structured_runtime_artifact_0_3 import validate_structured_runtime_artifact_0_3
from ailig.validator import canonical_bytes,canonical_hash

class StructuredStoreError(ValueError):pass
class StructuredPackageStore03:
 def __init__(self,root:str|Path,max_object_bytes:int=32*1024*1024):
  if max_object_bytes<=0:raise StructuredStoreError("store limit must be positive")
  self.root=Path(root);self.objects=self.root/"objects";self.objects.mkdir(parents=True,exist_ok=True);self.max_object_bytes=max_object_bytes
 @staticmethod
 def _identity(value:str)->str:
  if not isinstance(value,str) or len(value)!=64 or any(c not in "0123456789abcdef" for c in value):raise StructuredStoreError("invalid content identity")
  return value
 @staticmethod
 def _atomic(path:Path,data:bytes)->None:
  descriptor,temporary=tempfile.mkstemp(prefix=f".{path.name}.",dir=path.parent)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
   os.replace(temporary,path)
  finally:
   Path(temporary).unlink(missing_ok=True)
 def publish(self,artifact:Any)->str:
  artifact=validate_structured_runtime_artifact_0_3(artifact);identity=artifact["artifact_sha256"]
  if canonical_hash({k:v for k,v in artifact.items() if k!="artifact_sha256"})!=identity:raise StructuredStoreError("artifact identity mismatch")
  data=canonical_bytes(artifact)
  if len(data)>self.max_object_bytes:raise StructuredStoreError("object exceeds store byte limit")
  path=self.objects/f"{identity}.json"
  if path.exists() and path.read_bytes()!=data:raise StructuredStoreError("object collision or corruption")
  if not path.exists():self._atomic(path,data)
  return identity
 def load(self,identity:str)->dict[str,Any]:
  identity=self._identity(identity);path=self.objects/f"{identity}.json"
  try:value=json.loads(path.read_text(encoding="utf-8"))
  except Exception as error:raise StructuredStoreError(f"cannot load object {identity}") from error
  try:validate_structured_runtime_artifact_0_3(value)
  except Exception as error:raise StructuredStoreError("stored artifact validation failed") from error
  if value["artifact_sha256"]!=identity:raise StructuredStoreError("stored artifact identity mismatch")
  return value

def build_structured_package_lock_0_3(root_manifest_sha256:str,dependencies:list[dict[str,str]])->dict[str,Any]:
 if not isinstance(root_manifest_sha256,str) or len(root_manifest_sha256)!=64:raise ValueError("invalid root manifest identity")
 if not isinstance(dependencies,list) or any(not isinstance(v,dict) or set(v)!={"name","artifact_sha256"} for v in dependencies):raise ValueError("invalid locked dependencies")
 names=[v["name"] for v in dependencies]
 if names!=sorted(set(names)) or any(not isinstance(v["artifact_sha256"],str) or len(v["artifact_sha256"])!=64 for v in dependencies):raise ValueError("dependencies must be unique, sorted and content addressed")
 unsigned={"schema":"ailig.structured-package-lock/0.3","root_manifest_sha256":root_manifest_sha256,"dependencies":dependencies,"offline":True,"read_only":True};return {**unsigned,"lock_sha256":canonical_hash(unsigned)}
def validate_structured_package_lock_0_3(value:Any)->dict[str,Any]:
 if not isinstance(value,dict):raise ValueError("lock must be object")
 expected=build_structured_package_lock_0_3(value.get("root_manifest_sha256"),value.get("dependencies"))
 if not equal(expected, value):raise ValueError("structured package lock mismatch")
 return value
def resolve_structured_package_lock_0_3(lock:Any,store:StructuredPackageStore03)->dict[str,dict[str,Any]]:
 lock=validate_structured_package_lock_0_3(lock);resolved={}
 for dependency in lock["dependencies"]:resolved[dependency["name"]]=store.load(dependency["artifact_sha256"])
 return resolved
