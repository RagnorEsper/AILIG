"""Locked multi-package structured project build and test workflow 0.3."""
from __future__ import annotations
import hashlib
from typing import Any
from ailig.memory_json_0_4 import equal
from ailig.g_structured_linker_0_3 import link_g_structured_packages_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
from ailig.structured_project_0_3 import validate_structured_project_manifest_0_3
from ailig.structured_package_store_0_3 import validate_structured_package_lock_0_3
from ailig.validator import canonical_hash
def build_locked_structured_project_0_3(manifest:Any,source:str,lock:Any,resolved:dict[str,dict[str,Any]])->dict[str,Any]:
 manifest=validate_structured_project_manifest_0_3(manifest);lock=validate_structured_package_lock_0_3(lock)
 if lock["root_manifest_sha256"]!=manifest["manifest_sha256"]:raise ValueError("lock belongs to another root manifest")
 actual=hashlib.sha256(source.encode()).hexdigest()
 if actual!=manifest["source_sha256"]:raise ValueError("root source identity mismatch")
 link=link_g_structured_packages_0_3(source,lock,resolved)
 if manifest["entrypoint"] not in link["linked"]["entrypoints"]:raise ValueError("root entrypoint is not exported")
 unsigned={"schema":"ailig.locked-structured-project-build/0.3","manifest_sha256":manifest["manifest_sha256"],"source_sha256":actual,"lock_sha256":lock["lock_sha256"],"link":link,"entrypoint":manifest["entrypoint"],"limits":manifest["limits"],"read_only":True};return {**unsigned,"build_sha256":canonical_hash(unsigned)}
def validate_locked_structured_project_build_0_3(value:Any,manifest:Any,source:str,lock:Any,resolved:Any)->dict[str,Any]:
 if not equal(build_locked_structured_project_0_3(manifest,source,lock,resolved), value):raise ValueError("locked structured project build mismatch")
 return value
def run_locked_structured_project_tests_0_3(build:Any,manifest:Any)->dict[str,Any]:
 manifest=validate_structured_project_manifest_0_3(manifest)
 if not isinstance(build,dict) or build.get("manifest_sha256")!=manifest["manifest_sha256"]:raise ValueError("build and root manifest differ")
 results=[]
 for test in manifest["tests"]:
  outcome=execute_structured_linked_module_outcome_0_3(build["link"]["linked"],build["entrypoint"],test["arguments"],build["limits"]);observed={"status":outcome["status"]}
  if outcome["status"]=="succeeded":observed["value"]=outcome["receipt"]["result"]["value"]
  else:observed["failure_code"]=outcome["failure"]["code"]
  results.append({"name":test["name"],"passed":equal(test["expected"], observed),"expected":test["expected"],"observed":observed,"outcome_sha256":outcome["outcome_sha256"]})
 unsigned={"schema":"ailig.locked-structured-project-test-report/0.3","build_sha256":build["build_sha256"],"passed":all(item["passed"] for item in results),"results":results,"read_only":True};return {**unsigned,"report_sha256":canonical_hash(unsigned)}
