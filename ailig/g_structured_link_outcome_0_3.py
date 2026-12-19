"""Total hash-bound outcome for structured package linking 0.3."""
from __future__ import annotations
import hashlib
from typing import Any
from ailig.g_structured_linker_0_3 import link_g_structured_packages_0_3
from ailig.validator import canonical_hash
def _failure(phase:str,code:str,detail:str)->dict[str,str]:return {"phase":phase,"code":code,"detail":detail}
def _classify(message:str)->dict[str,str]:
 if message.startswith("undeclared package call:"):return _failure("import","undeclared_call","package call requires an explicit import")
 if "inventory" in message:return _failure("resolution","invalid_inventory","resolved package inventory differs from lock")
 if "identity differs" in message:return _failure("resolution","identity_mismatch","resolved package identity differs from lock")
 if "not locked" in message:return _failure("import","package_not_locked","import package is absent from lock")
 if "lock" in message:return _failure("lock","invalid_lock","package lock validation or binding failed")
 if "not exported" in message:return _failure("import","function_not_exported","imported function is not exported")
 if "signature mismatch" in message:return _failure("import","signature_mismatch","import signature differs from package artifact")
 if "collides" in message:return _failure("link","symbol_collision","qualified package symbol collides with root")
 return _failure("link","link_failed","validated inputs could not be linked")
def link_g_structured_packages_outcome_0_3(source:Any,lock:Any,resolved:Any)->dict[str,Any]:
 source_bytes=source.encode("utf-8") if isinstance(source,str) else b"";base={"schema":"ailig.structured-package-link-outcome/0.3","source_sha256":hashlib.sha256(source_bytes).hexdigest(),"lock_input_sha256":canonical_hash(lock),"resolved_input_sha256":canonical_hash(resolved),"read_only":True};link=None;failure=None
 if not isinstance(source,str):failure=_failure("source","invalid_source","source must be UTF-8 text")
 elif not isinstance(resolved,dict):failure=_failure("resolution","invalid_inventory","resolved packages must be an object")
 else:
  try:link=link_g_structured_packages_0_3(source,lock,resolved)
  except Exception as error:failure=_classify(str(error))
 unsigned={**base,"status":"succeeded" if failure is None else "failed","link":link,"failure":failure};return {**unsigned,"outcome_sha256":canonical_hash(unsigned)}
def validate_g_structured_package_link_outcome_0_3(value:Any,source:Any,lock:Any,resolved:Any)->dict[str,Any]:
 if value!=link_g_structured_packages_outcome_0_3(source,lock,resolved):raise ValueError("structured package link outcome mismatch")
 return value
