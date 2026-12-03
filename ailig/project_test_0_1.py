"""Canonical project test cases and reports for AILIG 0.1."""

from __future__ import annotations

import re
from typing import Any

from ailig.validator import ValidationError, canonical_hash

NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def _identity(value: dict[str, Any], field: str) -> None:
    identity = value.get(field)
    if not isinstance(identity, str) or not HASH_RE.fullmatch(identity):
        raise ValidationError(f"$.{field}", "invalid identity")
    unsigned = dict(value)
    del unsigned[field]
    if identity != canonical_hash(unsigned):
        raise ValidationError(f"$.{field}", "identity mismatch")


def build_project_test_case_0_1(*, name: str, arguments: list[Any], expected_value: Any, entrypoint: str = "main") -> dict[str, Any]:
    unsigned = {
        "schema": "ailig.test-case/0.1", "name": name, "entrypoint": entrypoint,
        "arguments": arguments, "expected": {"status": "succeeded", "value": expected_value},
        "read_only": True,
    }
    return validate_project_test_case_0_1({**unsigned, "test_sha256": canonical_hash(unsigned)})


def validate_project_test_case_0_1(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "name", "entrypoint", "arguments", "expected", "read_only", "test_sha256",
    }:
        raise ValidationError("$", "invalid test case fields")
    if value["schema"] != "ailig.test-case/0.1" or value["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported or mutating test case")
    for key in ("name", "entrypoint"):
        if not isinstance(value[key], str) or not NAME_RE.fullmatch(value[key]):
            raise ValidationError(f"$.{key}", "invalid test identifier")
    if not isinstance(value["arguments"], list) or any(type(item) not in (bool, int) for item in value["arguments"]):
        raise ValidationError("$.arguments", "arguments must be bool/i64 scalars")
    expected = value["expected"]
    if not isinstance(expected, dict) or set(expected) != {"status", "value"} or expected["status"] != "succeeded":
        raise ValidationError("$.expected", "only succeeded scalar expectations are supported")
    if type(expected["value"]) not in (bool, int):
        raise ValidationError("$.expected.value", "expected value must be bool/i64")
    _identity(value, "test_sha256")
    return value


def validate_project_test_report_0_1(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {
        "schema", "project_sha256", "status", "total", "passed", "failed", "cases",
        "read_only", "report_sha256",
    }:
        raise ValidationError("$", "invalid test report fields")
    if value["schema"] != "ailig.test-report/0.1" or value["read_only"] is not True:
        raise ValidationError("$.schema", "unsupported or mutating test report")
    if not isinstance(value["project_sha256"], str) or not HASH_RE.fullmatch(value["project_sha256"]):
        raise ValidationError("$.project_sha256", "invalid project identity")
    cases = value["cases"]
    if not isinstance(cases, list) or not cases:
        raise ValidationError("$.cases", "test report must contain cases")
    names: list[str] = []
    passed = 0
    for index, case in enumerate(cases):
        if not isinstance(case, dict) or set(case) != {"name", "test_sha256", "status", "result_sha256", "transaction_sha256"}:
            raise ValidationError(f"$.cases[{index}]", "invalid test result fields")
        names.append(case["name"])
        if case["status"] not in ("passed", "failed"):
            raise ValidationError(f"$.cases[{index}].status", "invalid test status")
        for field in ("test_sha256", "result_sha256", "transaction_sha256"):
            if not isinstance(case[field], str) or not HASH_RE.fullmatch(case[field]):
                raise ValidationError(f"$.cases[{index}].{field}", "invalid identity")
        passed += case["status"] == "passed"
    if names != sorted(names) or len(names) != len(set(names)):
        raise ValidationError("$.cases", "cases must be unique and sorted")
    total = len(cases)
    if (value["total"], value["passed"], value["failed"]) != (total, passed, total - passed):
        raise ValidationError("$.total", "test counts mismatch")
    if value["status"] != ("passed" if passed == total else "failed"):
        raise ValidationError("$.status", "report status mismatch")
    _identity(value, "report_sha256")
    return value
