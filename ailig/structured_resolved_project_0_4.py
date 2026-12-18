"""One-shot resolve, build and test workflow for structured AILIG packages 0.4."""
from __future__ import annotations
from typing import Any
from ailig.memory_json_0_4 import equal
from ailig.structured_dependency_solver_0_4 import flatten_structured_package_lock_0_4,solve_structured_package_lock_0_4
from ailig.structured_multi_project_0_3 import build_locked_structured_project_0_3,run_locked_structured_project_tests_0_3
from ailig.structured_package_store_0_3 import StructuredPackageStore03,resolve_structured_package_lock_0_3
from ailig.structured_project_0_3 import validate_structured_project_manifest_0_3
from ailig.structured_release_trust_0_4 import validate_trusted_structured_release_registry_0_4
from ailig.validator import canonical_hash

def build_resolved_structured_project_0_4(manifest:Any,source:str,requirements:list[dict[str,str]],releases:list[dict[str,Any]],store:StructuredPackageStore03)->dict[str,Any]:
 manifest=validate_structured_project_manifest_0_3(manifest);lock=solve_structured_package_lock_0_4(manifest["manifest_sha256"],requirements,releases);flat=flatten_structured_package_lock_0_4(lock,releases);resolved=resolve_structured_package_lock_0_3(flat,store);build=build_locked_structured_project_0_3(manifest,source,flat,resolved)
 unsigned={"schema":"ailig.resolved-structured-project-build/0.4","manifest_sha256":manifest["manifest_sha256"],"lock":lock,"build":build,"read_only":True};return {**unsigned,"resolved_build_sha256":canonical_hash(unsigned)}

def validate_resolved_structured_project_build_0_4(value:Any,manifest:Any,source:str,requirements:Any,releases:Any,store:StructuredPackageStore03)->dict[str,Any]:
 if not equal(build_resolved_structured_project_0_4(manifest,source,requirements,releases,store), value):raise ValueError("resolved structured project build mismatch")
 return value

def run_resolved_structured_project_tests_0_4(value:Any,manifest:Any)->dict[str,Any]:
 if not isinstance(value,dict) or value.get("schema")!="ailig.resolved-structured-project-build/0.4":raise ValueError("invalid resolved structured project build")
 report=run_locked_structured_project_tests_0_3(value["build"],manifest);unsigned={"schema":"ailig.resolved-structured-project-test-report/0.4","resolved_build_sha256":value["resolved_build_sha256"],"report":report,"passed":report["passed"],"read_only":True};return {**unsigned,"resolved_report_sha256":canonical_hash(unsigned)}
def build_trusted_resolved_structured_project_0_4(manifest:Any,source:str,requirements:Any,registry:Any,policy:Any,store:StructuredPackageStore03)->dict[str,Any]:
 registry=validate_trusted_structured_release_registry_0_4(registry,policy);build=build_resolved_structured_project_0_4(manifest,source,requirements,registry["releases"],store);unsigned={"schema":"ailig.trusted-resolved-structured-project-build/0.4","registry_sha256":registry["registry_sha256"],"policy_sha256":policy["policy_sha256"],"resolved_build":build,"read_only":True};return {**unsigned,"trusted_build_sha256":canonical_hash(unsigned)}
