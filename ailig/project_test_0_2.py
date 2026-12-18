"""Deterministic reports for multi-source AILIG project tests."""

from __future__ import annotations

import re
from typing import Any

from ailig.memory_json_0_4 import equal
from ailig.project_build_0_2 import execute_project_build_values_0_2, validate_project_build_0_2
from ailig.project_test_0_1 import validate_project_test_case_0_1
from ailig.validator import ValidationError, canonical_hash

HASH = re.compile(r"^[0-9a-f]{64}$")


def validate_project_test_report_0_2(value: Any) -> dict[str, Any]:
    fields = {"schema", "project_sha256", "build_sha256", "status", "total", "passed", "failed", "cases", "read_only", "report_sha256"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValidationError("$", "invalid test report 0.2 fields")
    if value["schema"] != "ailig.test-report/0.2" or value["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported test report 0.2")
    if any(not isinstance(value[field], str) or not HASH.fullmatch(value[field]) for field in ("project_sha256", "build_sha256")):
        raise ValidationError("$.project_sha256", "invalid build identity")
    cases = value["cases"]
    if not isinstance(cases, list) or not cases:
        raise ValidationError("$.cases", "test report must contain cases")
    names, passed = [], 0
    for index, case in enumerate(cases):
        if not isinstance(case, dict) or set(case) != {"name", "test_sha256", "status", "outcome_sha256"}:
            raise ValidationError(f"$.cases[{index}]", "invalid test result fields")
        names.append(case["name"])
        if case["status"] not in ("passed", "failed"):
            raise ValidationError(f"$.cases[{index}].status", "invalid status")
        if any(not isinstance(case[field], str) or not HASH.fullmatch(case[field]) for field in ("test_sha256", "outcome_sha256")):
            raise ValidationError(f"$.cases[{index}]", "invalid identity")
        passed += case["status"] == "passed"
    if names != sorted(set(names)):
        raise ValidationError("$.cases", "cases must be unique and sorted")
    total = len(cases)
    if (value["total"], value["passed"], value["failed"]) != (total, passed, total - passed):
        raise ValidationError("$.total", "test counts mismatch")
    if value["status"] != ("passed" if passed == total else "failed"):
        raise ValidationError("$.status", "report status mismatch")
    unsigned = dict(value)
    identity = unsigned.pop("report_sha256", None)
    if not isinstance(identity, str) or not HASH.fullmatch(identity) or identity != canonical_hash(unsigned):
        raise ValidationError("$.report_sha256", "identity mismatch")
    return value


def run_project_tests_0_2(build: dict[str, Any], tests: list[dict[str, Any]]) -> dict[str, Any]:
    validate_project_build_0_2(build)
    return _run_project_tests(build, tests, execute_project_build_values_0_2)


def run_project_tests_0_3(build: dict[str, Any], tests: list[dict[str, Any]]) -> dict[str, Any]:
    from ailig.project_build_0_3 import execute_project_build_values_0_3, validate_project_build_0_3
    validate_project_build_0_3(build)
    return _run_project_tests(build, tests, execute_project_build_values_0_3)


def run_project_tests_0_4(build: dict[str, Any], tests: list[dict[str, Any]]) -> dict[str, Any]:
    from ailig.project_build_0_4 import execute_project_build_values_0_4, validate_project_build_0_4
    validate_project_build_0_4(build)
    return _run_project_tests(build, tests, execute_project_build_values_0_4)


def _run_project_tests(build: dict[str, Any], tests: list[dict[str, Any]], execute: Any) -> dict[str, Any]:
    if not tests:
        raise ValueError("project has no tests")
    entrypoint = build["project"]["entrypoint"]
    results, passed = [], 0
    for test in sorted(tests, key=lambda item: item["name"]):
        validate_project_test_case_0_1(test)
        if test["entrypoint"] != entrypoint:
            raise ValueError("test entrypoint differs from project entrypoint")
        outcome = execute(build, test["arguments"])
        ok = outcome["status"] == "succeeded" and equal(test["expected"]["value"], outcome["receipt"]["result"]["value"])
        passed += ok
        results.append({"name": test["name"], "test_sha256": test["test_sha256"], "status": "passed" if ok else "failed", "outcome_sha256": outcome["outcome_sha256"]})
    report = {"schema": "ailig.test-report/0.2", "project_sha256": build["project"]["project_sha256"], "build_sha256": build["build_sha256"], "status": "passed" if passed == len(results) else "failed", "total": len(results), "passed": passed, "failed": len(results) - passed, "cases": results, "read_only": True}
    report["report_sha256"] = canonical_hash(report)
    return validate_project_test_report_0_2(report)
