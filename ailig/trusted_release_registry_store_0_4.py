"""Atomic generation store for replay-verifiable trusted release registries 0.4."""
from __future__ import annotations
import json,os,tempfile,re
from pathlib import Path
from typing import Any
from ailig.structured_release_trust_0_4 import validate_trusted_structured_release_registry_0_4
from ailig.validator import canonical_bytes
HASH=re.compile(r"^[0-9a-f]{64}$")
class TrustedRegistryStoreError(ValueError):pass
class TrustedReleaseRegistryStore04:
 def __init__(self,root:str|Path):self.root=Path(root);self.generations=self.root/"generations";self.refs=self.root/"refs";self.generations.mkdir(parents=True,exist_ok=True);self.refs.mkdir(parents=True,exist_ok=True)
 @staticmethod
 def _atomic(path:Path,data:bytes)->None:
  descriptor,temporary=tempfile.mkstemp(prefix=f".{path.name}.",dir=path.parent)
  try:
   with os.fdopen(descriptor,"wb") as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
   os.replace(temporary,path)
  finally:Path(temporary).unlink(missing_ok=True)
 def publish(self,registry:Any,policy:Any)->str:
  registry=validate_trusted_structured_release_registry_0_4(registry,policy);identity=registry["registry_sha256"];data=canonical_bytes(registry);path=self.generations/f"{identity}.json"
  if path.exists() and path.read_bytes()!=data:raise TrustedRegistryStoreError("registry generation collision or corruption")
  if not path.exists():self._atomic(path,data)
  self._atomic(self.refs/"current",f"{identity}\n".encode("ascii"));return identity
 def load(self,identity:str,policy:Any)->dict[str,Any]:
  if not isinstance(identity,str) or HASH.fullmatch(identity) is None:raise TrustedRegistryStoreError("invalid registry identity")
  try:value=json.loads((self.generations/f"{identity}.json").read_text(encoding="utf-8"))
  except Exception as error:raise TrustedRegistryStoreError(f"cannot load registry generation {identity}") from error
  try:validate_trusted_structured_release_registry_0_4(value,policy)
  except Exception as error:raise TrustedRegistryStoreError("stored trusted registry validation failed") from error
  if value["registry_sha256"]!=identity:raise TrustedRegistryStoreError("stored registry identity mismatch")
  return value
 def current(self,policy:Any)->dict[str,Any]:
  try:identity=(self.refs/"current").read_text(encoding="ascii").strip()
  except Exception as error:raise TrustedRegistryStoreError("trusted registry has no current generation") from error
  return self.load(identity,policy)
 def rollback(self,identity:str,policy:Any)->dict[str,Any]:
  value=self.load(identity,policy);self._atomic(self.refs/"current",f"{identity}\n".encode("ascii"));return value
