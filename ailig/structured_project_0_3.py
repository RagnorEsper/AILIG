"""Hermetic structured AILIG-G project builds and declarative tests 0.3."""
from __future__ import annotations
import hashlib
from typing import Any
from ailig.memory_json_0_4 import equal
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.g_structured_source_map_0_3 import build_g_structured_source_map_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.validator import canonical_hash
from ailig.structured_runtime_artifact_0_3 import build_structured_runtime_artifact_0_3

def build_structured_project_manifest_0_3(name:str,source_path:str,source_sha256:str,entrypoint:str,limits:dict[str,Any],tests:list[dict[str,Any]])->dict[str,Any]:
    if not isinstance(name,str) or not name or not isinstance(source_path,str) or not source_path or "\\" in source_path:raise ValueError("invalid structured project identity")
    if not isinstance(source_sha256,str) or len(source_sha256)!=64:raise ValueError("invalid source identity")
    validate_structured_linked_execution_limits_0_3(limits)
    if not isinstance(tests,list) or any(not isinstance(test,dict) or set(test)!={"name","arguments","expected"} for test in tests):raise ValueError("invalid declarative tests")
    names=[test["name"] for test in tests]
    if names!=sorted(set(names)):raise ValueError("test names must be unique and sorted")
    unsigned={"schema":"ailig.structured-project-manifest/0.3","name":name,"source_path":source_path,"source_sha256":source_sha256,"entrypoint":entrypoint,"limits":limits,"tests":tests,"read_only":True};return {**unsigned,"manifest_sha256":canonical_hash(unsigned)}

def validate_structured_project_manifest_0_3(value:Any)->dict[str,Any]:
    if not isinstance(value,dict):raise ValueError("manifest must be object")
    expected=build_structured_project_manifest_0_3(value.get("name"),value.get("source_path"),value.get("source_sha256"),value.get("entrypoint"),value.get("limits"),value.get("tests"))
    if not equal(expected, value):raise ValueError("structured project manifest mismatch")
    return value

def build_structured_project_0_3(manifest:Any,source:str)->dict[str,Any]:
    validate_structured_project_manifest_0_3(manifest);actual=hashlib.sha256(source.encode("utf-8")).hexdigest()
    if actual!=manifest["source_sha256"]:raise ValueError("project source identity mismatch")
    interface,bodies,linked=compile_g_structured_0_3(source);source_map=build_g_structured_source_map_0_3(source,manifest["source_path"])
    if manifest["entrypoint"] not in linked["entrypoints"]:raise ValueError("project entrypoint is not exported")
    unsigned={"schema":"ailig.structured-project-build/0.3","manifest_sha256":manifest["manifest_sha256"],"source_sha256":actual,"interface":interface,"bodies":bodies,"linked":linked,"source_map":source_map,"entrypoint":manifest["entrypoint"],"limits":manifest["limits"],"read_only":True};return {**unsigned,"build_sha256":canonical_hash(unsigned)}

def validate_structured_project_build_0_3(value:Any,manifest:Any,source:str)->dict[str,Any]:
    if not equal(build_structured_project_0_3(manifest,source), value):raise ValueError("structured project build mismatch")
    return value

def run_structured_project_tests_0_3(build:Any,manifest:Any)->dict[str,Any]:
    validate_structured_project_manifest_0_3(manifest)
    fields={"schema","manifest_sha256","source_sha256","interface","bodies","linked","source_map","entrypoint","limits","read_only","build_sha256"}
    if not isinstance(build,dict) or set(build)!=fields or build.get("schema")!="ailig.structured-project-build/0.3" or build.get("read_only") is not True:raise ValueError("invalid structured project build fields")
    unsigned=dict(build);identity=unsigned.pop("build_sha256")
    if identity!=canonical_hash(unsigned):raise ValueError("structured project build identity mismatch")
    if any(build[field]!=manifest[field] for field in ("manifest_sha256","source_sha256","entrypoint","limits")):raise ValueError("build and manifest differ")
    build_structured_runtime_artifact_0_3(build)
    if build["source_map"]["source_name"]!=manifest["source_path"] or build["interface"]!=build["linked"]["interface"] or build["bodies"]!={body["function"]:body for body in build["linked"]["bodies"]}:raise ValueError("structured project build components differ")
    results=[]
    for test in manifest["tests"]:
        outcome=execute_structured_linked_module_outcome_0_3(build["linked"],build["entrypoint"],test["arguments"],build["limits"]);expected=test["expected"]
        observed={"status":outcome["status"]}
        if outcome["status"]=="succeeded":observed["value"]=outcome["receipt"]["result"]["value"]
        else:observed["failure_code"]=outcome["failure"]["code"]
        results.append({"name":test["name"],"passed":equal(expected, observed),"expected":expected,"observed":observed,"outcome_sha256":outcome["outcome_sha256"]})
    unsigned={"schema":"ailig.structured-project-test-report/0.3","build_sha256":build["build_sha256"],"passed":all(item["passed"] for item in results),"results":results,"read_only":True};return {**unsigned,"report_sha256":canonical_hash(unsigned)}
