"""Deterministic project, build and test contracts for bounded AILIG 0.3."""
from __future__ import annotations

import hashlib
import re
from typing import Any

from ailig.memory_json_0_4 import equal
from ailig.bounded_execution_outcome_0_3 import execute_typed_function_body_outcome_0_3
from ailig.g_bounded_parser_0_3 import compile_g_bounded_0_3
from ailig.g_bounded_source_map_0_3 import build_g_bounded_source_map_0_3
from ailig.project_manifest_0_1 import ENTRYPOINT_RE, NAME_RE
from ailig.project_manifest_0_2 import _valid_semver, _valid_source
from ailig.validator import ValidationError, canonical_hash

HASH = re.compile(r"^[0-9a-f]{64}$")


def build_bounded_project_manifest_0_3(*, name: str, version: str, source: str, entrypoint: str = "main", max_live_capacity_bytes: int) -> dict[str, Any]:
    unsigned = {"schema": "ailig.bounded-project/0.3", "name": name, "version": version, "language": "0.3", "profile": "pure", "source": source, "entrypoint": entrypoint, "max_live_capacity_bytes": max_live_capacity_bytes, "read_only": True}
    return validate_bounded_project_manifest_0_3({**unsigned, "project_sha256": canonical_hash(unsigned)})


def validate_bounded_project_manifest_0_3(value: Any) -> dict[str, Any]:
    fields = {"schema", "name", "version", "language", "profile", "source", "entrypoint", "max_live_capacity_bytes", "read_only", "project_sha256"}
    if not isinstance(value, dict) or set(value) != fields or value.get("schema") != "ailig.bounded-project/0.3" or value.get("language") != "0.3" or value.get("profile") != "pure" or value.get("read_only") is not True:
        raise ValidationError("$", "invalid bounded project 0.3 contract")
    if not isinstance(value["name"], str) or NAME_RE.fullmatch(value["name"]) is None or not _valid_semver(value["version"]):
        raise ValidationError("$.name", "invalid project name or version")
    if not isinstance(value["source"], str) or not _valid_source(value["source"]):
        raise ValidationError("$.source", "source must be one safe normalized AILIG path")
    if not isinstance(value["entrypoint"], str) or ENTRYPOINT_RE.fullmatch(value["entrypoint"]) is None:
        raise ValidationError("$.entrypoint", "invalid entrypoint")
    limit = value["max_live_capacity_bytes"]
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0 or limit > 2**63 - 1:
        raise ValidationError("$.max_live_capacity_bytes", "invalid bounded execution limit")
    unsigned = dict(value); identity = unsigned.pop("project_sha256", None)
    if not isinstance(identity, str) or HASH.fullmatch(identity) is None or identity != canonical_hash(unsigned):
        raise ValidationError("$.project_sha256", "project identity mismatch")
    return value


def build_bounded_project_0_3(project: dict[str, Any], source: str) -> dict[str, Any]:
    project = validate_bounded_project_manifest_0_3(project)
    interface, bodies = compile_g_bounded_0_3(source)
    if project["entrypoint"] not in bodies:
        raise ValidationError("$.entrypoint", "entrypoint is not defined")
    source_map = build_g_bounded_source_map_0_3(source, project["source"], interface, bodies)
    source_record = {"path": project["source"], "text": source, "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest()}
    unsigned = {"schema": "ailig.bounded-project-build/0.3", "project": project, "source": source_record, "interface": interface, "bodies": bodies, "source_map": source_map, "read_only": True}
    return validate_bounded_project_build_0_3({**unsigned, "build_sha256": canonical_hash(unsigned)})


def validate_bounded_project_build_0_3(value: Any) -> dict[str, Any]:
    fields = {"schema", "project", "source", "interface", "bodies", "source_map", "read_only", "build_sha256"}
    if not isinstance(value, dict) or set(value) != fields or value.get("schema") != "ailig.bounded-project-build/0.3" or value.get("read_only") is not True:
        raise ValidationError("$", "invalid bounded project build 0.3 fields")
    project = validate_bounded_project_manifest_0_3(value["project"]); source_record = value["source"]
    if not isinstance(source_record, dict) or set(source_record) != {"path", "text", "source_sha256"} or source_record.get("path") != project["source"] or not isinstance(source_record.get("text"), str) or source_record.get("source_sha256") != hashlib.sha256(source_record["text"].encode("utf-8")).hexdigest():
        raise ValidationError("$.source", "invalid source record")
    try:
        interface, bodies = compile_g_bounded_0_3(source_record["text"])
        source_map = build_g_bounded_source_map_0_3(source_record["text"], source_record["path"], interface, bodies)
    except Exception as error:
        raise ValidationError("$.source", f"bounded source does not compile: {error}") from error
    if project["entrypoint"] not in bodies or (value["interface"], value["bodies"], value["source_map"]) != (interface, bodies, source_map):
        raise ValidationError("$.interface", "build compilation members mismatch")
    unsigned = dict(value); identity = unsigned.pop("build_sha256", None)
    if not isinstance(identity, str) or HASH.fullmatch(identity) is None or identity != canonical_hash(unsigned):
        raise ValidationError("$.build_sha256", "build identity mismatch")
    return value


def execute_bounded_project_0_3(build: dict[str, Any], arguments: Any) -> dict[str, Any]:
    build = validate_bounded_project_build_0_3(build); project = build["project"]
    return execute_typed_function_body_outcome_0_3(build["bodies"][project["entrypoint"]], arguments, max_live_capacity_bytes=project["max_live_capacity_bytes"])


def build_bounded_test_case_0_3(name: str, arguments: Any, expected: Any) -> dict[str, Any]:
    if not isinstance(name, str) or NAME_RE.fullmatch(name) is None:
        raise ValidationError("$.name", "invalid test name")
    unsigned = {"schema": "ailig.bounded-test-case/0.3", "name": name, "arguments": arguments, "expected": expected, "read_only": True}
    return {**unsigned, "test_sha256": canonical_hash(unsigned)}


def run_bounded_project_tests_0_3(build: dict[str, Any], tests: list[dict[str, Any]]) -> dict[str, Any]:
    build = validate_bounded_project_build_0_3(build)
    if not isinstance(tests, list) or not tests:
        raise ValidationError("$.tests", "project tests must be a non-empty array")
    results = []; names = []
    for test in sorted(tests, key=lambda item: item.get("name", "") if isinstance(item, dict) else ""):
        if not isinstance(test, dict) or set(test) != {"schema", "name", "arguments", "expected", "read_only", "test_sha256"} or test.get("schema") != "ailig.bounded-test-case/0.3" or test.get("read_only") is not True:
            raise ValidationError("$.tests", "invalid bounded test case")
        expected_test = build_bounded_test_case_0_3(test["name"], test["arguments"], test["expected"])
        if test != expected_test:
            raise ValidationError("$.tests", "test case identity mismatch")
        names.append(test["name"]); outcome = execute_bounded_project_0_3(build, test["arguments"])
        passed = outcome["status"] == "succeeded" and equal(test["expected"], outcome["receipt"]["result"]["value"])
        results.append({"name": test["name"], "test_sha256": test["test_sha256"], "status": "passed" if passed else "failed", "outcome_sha256": outcome["outcome_sha256"]})
    if names != sorted(set(names)):
        raise ValidationError("$.tests", "test names must be unique")
    passed_count = sum(item["status"] == "passed" for item in results)
    unsigned = {"schema": "ailig.bounded-test-report/0.3", "project_sha256": build["project"]["project_sha256"], "build_sha256": build["build_sha256"], "status": "passed" if passed_count == len(results) else "failed", "total": len(results), "passed": passed_count, "failed": len(results) - passed_count, "cases": results, "read_only": True}
    return {**unsigned, "report_sha256": canonical_hash(unsigned)}

