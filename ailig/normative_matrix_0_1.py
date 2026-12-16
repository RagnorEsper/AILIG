"""Deterministic R1 inventory of AILIG normative authorities and semantic gaps."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from ailig.validator import ValidationError, canonical_hash


ROOT = Path(__file__).resolve().parent
SPEC_ROOT = ROOT / "spec"
SCHEMA_ROOT = ROOT / "schemas"
EVIDENCE_PATH = ROOT / "evidence" / "normative_matrix_0_1.json"
MATRIX_SCHEMA = "ailig.normative-matrix/0.1"
ALLOWED_CLASSIFICATIONS = ("experimental", "informative", "normative", "superseded")
DEFAULT_CLASSIFICATION = "experimental"
CLASSIFICATION_RULES_VERSION = "0.1"

INFORMATIVE_SPECIFICATIONS = {
    "BENCHMARK_BASELINE.md",
    "CHARTER.md",
    "CONSULTATION_2026-07-29_DUAL_LOWERING.md",
    "COVERAGE_GUIDED_FUZZING.md",
    "DIFFERENTIAL_TESTING.md",
    "EXECUTION_DIFFERENTIAL.md",
    "NORMATIVE_MATRIX_0_1.md",
    "PURE_FUZZING.md",
    "THREAT_MODEL.md",
}
NORMATIVE_SPECIFICATIONS = {
    "MEMORY_EXECUTION_0_4.md",
    "G_MEMORY_0_4.md",
    "PHYSICAL_LAYOUT_0_4.md",
    "PROVENANCE_MEMORY_0_4.md",
    "AILIG_DEVELOPER_PREVIEW_GATES.md",
    "AILIG_PROFILE_ARCHITECTURE_0_2.md",
    "CHAR_SEMANTICS_0_3.md",
    "FLOATING_POINT_REPRODUCIBLE_0_4.md",
    "FLOATING_POINT_CONVERSIONS_0_4.md",
    "FIXED_WIDTH_INTEGER_SEMANTICS_0_3.md",
    "PROFILE_COMPATIBILITY_FREEZE_0_3.md",
    "ASYNC_EXECUTION_MODEL_0_1.md",
    "CIR_PROMOTION_POLICY_0_2.md",
    "EXTERNAL_AI_CONSULTATION_POLICY.md",
    "NAMESPACE_POLICY_0_1.md",
    "PURE_FREEZE_CONFORMANCE_0_3.md",
    "RESULT_SEMANTICS_0_3.md",
    "PROVENANCE_POLICY.md",
}
SUPERSEDED_REGISTRIES = {
    "LANGUAGE_TYPE_REGISTRY_0_2.json": "spec/LANGUAGE_TYPE_REGISTRY_0_3.json",
    "OPERATION_REGISTRY_0_1.json": "spec/OPERATION_REGISTRY_0_3.json",
}
NORMATIVE_STATUS_MARKERS = (
    "active gate",
    "active project policy",
    "active release checklist",
    "accepted direction",
    "bootstrap normative",
    "contrato bootstrap normativo",
    "normative bootstrap",
    "normative core",
    "normative design gate",
    "normative draft",
    "requisito arquitetural",
)
SEMANTIC_ID = re.compile(r"^ailig\.[a-z0-9_.-]+/0\.[0-9]+$")
VERSION_IN_ID = re.compile(r"/(0\.[0-9]+)$")
VERSION_IN_PATH = re.compile(r"(?:^|[_-])0[._]([0-9]+)(?=[._-]|$)")


def _relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _file_hash(path: Path) -> str:
    data = path.read_bytes()
    if b"\r\n" in data:
        raise ValidationError(str(path), "normative authorities require LF bytes as declared by .gitattributes; normalize the file before generating evidence")
    return hashlib.sha256(data).hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValidationError(_relative(path), f"invalid JSON: {error}") from error
    if not isinstance(value, dict):
        raise ValidationError(_relative(path), "top-level JSON value must be an object")
    return value


def _version_from_path(path: Path) -> str | None:
    matches = VERSION_IN_PATH.findall(path.name)
    return f"0.{matches[-1]}" if matches else None


def _version_from_identity(identity: str) -> str | None:
    match = VERSION_IN_ID.search(identity)
    return match.group(1) if match else None


def _status_paragraph(text: str) -> str:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("Status:"):
            continue
        status = [line.removeprefix("Status:").strip()]
        for continuation in lines[index + 1 :]:
            if not continuation.strip():
                break
            status.append(continuation.strip())
        return " ".join(status)
    return ""


def _title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def _classification_for_spec(path: Path, status: str) -> tuple[str, str, str | None]:
    name = path.name
    if name in INFORMATIVE_SPECIFICATIONS:
        return "informative", "explicit informational/governance document", None
    if name in NORMATIVE_SPECIFICATIONS:
        return "normative", "explicit R1 authority", None
    lowered = status.lower()
    if any(marker in lowered for marker in NORMATIVE_STATUS_MARKERS):
        return "normative", "explicit normative status paragraph", None
    return DEFAULT_CLASSIFICATION, "fail-closed default until explicit promotion", None


def _specifications() -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for path in sorted(SPEC_ROOT.glob("*.md"), key=lambda item: item.name):
        text = path.read_text(encoding="utf-8")
        status = _status_paragraph(text)
        classification, rationale, replacement = _classification_for_spec(path, status)
        entries.append(
            {
                "path": _relative(path),
                "sha256": _file_hash(path),
                "title": _title(text, path.stem),
                "version": _version_from_path(path),
                "status": status,
                "classification": classification,
                "rationale": rationale,
                "replacement": replacement,
            }
        )
    return entries


def _registries() -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for path in sorted(SPEC_ROOT.glob("*.json"), key=lambda item: item.name):
        value = _read_json(path)
        identity = value.get("schema")
        if not isinstance(identity, str) or not SEMANTIC_ID.fullmatch(identity):
            raise ValidationError(_relative(path), "registry has no versioned semantic schema identity")
        replacement = SUPERSEDED_REGISTRIES.get(path.name)
        entries.append(
            {
                "path": _relative(path),
                "sha256": _file_hash(path),
                "identity": identity,
                "version": _version_from_identity(identity),
                "classification": "superseded" if replacement else "normative",
                "rationale": (
                    "explicit supersedes relation in the replacement registry"
                    if replacement
                    else "machine-readable language authority"
                ),
                "replacement": replacement,
            }
        )
    return entries


def _walk_strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _walk_strings(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_strings(item)


def _schemas() -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for path in sorted(SCHEMA_ROOT.glob("*.json"), key=lambda item: item.name):
        value = _read_json(path)
        schema_id = value.get("$id")
        meta_schema = value.get("$schema")
        if not isinstance(schema_id, str) or not schema_id:
            raise ValidationError(_relative(path), "schema has no $id")
        if schema_id in seen_ids:
            raise ValidationError(_relative(path), f"duplicate schema $id: {schema_id}")
        if meta_schema != "https://json-schema.org/draft/2020-12/schema":
            raise ValidationError(_relative(path), "schema must use JSON Schema draft 2020-12")
        seen_ids.add(schema_id)
        semantic_ids = sorted({item for item in _walk_strings(value) if SEMANTIC_ID.fullmatch(item)})
        versions = sorted(
            {
                version
                for identity in semantic_ids
                if (version := _version_from_identity(identity)) is not None
            }
        )
        entries.append(
            {
                "path": _relative(path),
                "sha256": _file_hash(path),
                "schema_id": schema_id,
                "semantic_ids": semantic_ids,
                "versions": versions,
            }
        )
    return entries


def _version_summary(
    specifications: list[dict[str, Any]],
    registries: list[dict[str, Any]],
    schemas: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    counters: dict[str, Counter[str]] = {
        "specifications": Counter(
            item["version"] for item in specifications if item["version"] is not None
        ),
        "registries": Counter(item["version"] for item in registries),
        "schemas": Counter(version for item in schemas for version in item["versions"]),
    }
    versions = sorted({version for counter in counters.values() for version in counter})
    return [
        {
            "version": version,
            "specifications": counters["specifications"][version],
            "registries": counters["registries"][version],
            "schemas": counters["schemas"][version],
        }
        for version in versions
    ]


def _semantic_gaps() -> list[dict[str, Any]]:
    gaps = [
        {
            "area": "effects",
            "subject": "hosted-capability-abi",
            "state": "partial",
            "evidence": [
                "spec/OPERATION_REGISTRY_0_3.json",
                "spec/AILIG_DEVELOPER_PREVIEW_GATES.md",
                "spec/HOSTED_CLOCK_ABI_0_4.md",
                "spec/HOSTED_FILE_READ_ABI_0_4.md",
                "spec/HOSTED_FILE_CREATE_ABI_0_4.md",
                "spec/AILIG_M7_HOSTED_FLOW_0_4.md",
                "spec/AILIG_M7_FLOW_SOURCE_0_5.md",
                "spec/AILIG_M7_RESOURCES_0_5.md",
                "spec/AILIG_M7_VERIFIED_FLOW_0_5.md",
                "spec/AILIG_M7_NATIVE_HOST_0_5.md",
                "spec/AILIG_M7_PROTECTED_HOST_0_5.md",
            ],
            "required_action": "Promote clock, read-only files, explicit host-approved create-new and bounded approved-handle provider slices; verify protected deployment, durable approval and recovery, asynchronous completion, network trust policy and platform evidence before promotion. Flow 0.5 provides bounded sequencing, native dispatch and independent Rust replay.",
            "blocks": ["developer-preview.p0-usable-language"],
        },
        {
            "area": "effects",
            "subject": "systems-effects",
            "state": "partial",
            "evidence": [
                "spec/OPERATION_REGISTRY_0_3.json",
                "spec/MEMORY_MODEL_0_3.md",
                "spec/AILIG_M5_ATOMIC_U64_0_1.md",
            ],
            "required_action": "Extend the x86-64 atomic subset with shared memory semantics, ABI/FFI and device contracts. Test volatile and MMIO with negative conformance.",
            "blocks": ["developer-preview.p1-systems", "freestanding-backend"],
        },
        {
            "area": "representation",
            "subject": "ai-graph-patch",
            "state": "partial",
            "evidence": ["spec/AI_TYPED_PATCH_0_4.md", "spec/AILIG_DEVELOPER_PREVIEW_GATES.md"],
            "required_action": "Promote the bounded typed operation-patch slice after broader graph/refactoring conformance, behavioral repair evidence and exact-head CI.",
            "blocks": ["developer-preview.p0-semantics", "developer-preview.p1-ai-first"],
        },
    ]
    return sorted(gaps, key=lambda item: (item["area"], item["subject"]))


def build_normative_matrix(root: Path = ROOT) -> dict[str, Any]:
    if root.resolve() != ROOT.resolve():
        raise ValidationError("$", "alternate roots are not supported by the R1 baseline")
    specifications = _specifications()
    registries = _registries()
    schemas = _schemas()

    profiles_registry = _read_json(SPEC_ROOT / "LANGUAGE_PROFILE_REGISTRY_0_2.json")
    type_registry = _read_json(SPEC_ROOT / "LANGUAGE_TYPE_REGISTRY_0_3.json")
    operation_registry = _read_json(SPEC_ROOT / "OPERATION_REGISTRY_0_3.json")
    classification_counts = Counter(
        item["classification"] for item in [*specifications, *registries]
    )
    python_tests = sorted(_relative(path) for path in (ROOT / "tests").glob("test_*.py"))
    rust_tests = sorted(
        _relative(path) for path in (ROOT / "validator-rs" / "tests").glob("*.rs")
    )
    examples = sorted(_relative(path) for path in (ROOT / "examples").glob("*.ailig"))

    unsigned = {
        "schema": MATRIX_SCHEMA,
        "classification_policy": {
            "rules_version": CLASSIFICATION_RULES_VERSION,
            "allowed": list(ALLOWED_CLASSIFICATIONS),
            "default": DEFAULT_CLASSIFICATION,
            "default_reason": "fail-closed until an explicit status or classification promotes the document",
        },
        "profiles": profiles_registry["profiles"],
        "type_registry": {
            "identity": type_registry["schema"],
            "primitive_types": [item["id"] for item in type_registry["primitive_types"]],
            "constructors": [item["id"] for item in type_registry["constructors"]],
        },
        "operation_registry": {
            "identity": operation_registry["schema"],
            "supersedes": operation_registry.get("supersedes"),
            "operation_count": len(operation_registry["operations"]),
            "classes": dict(
                sorted(Counter(item["class"] for item in operation_registry["operations"].values()).items())
            ),
            "effects": sorted(
                {
                    effect
                    for item in operation_registry["operations"].values()
                    for effect in item["effects"]
                }
            ),
        },
        "specifications": specifications,
        "registries": registries,
        "schemas": schemas,
        "coverage": {
            "specification_documents": len(specifications),
            "registry_documents": len(registries),
            "json_schemas": len(schemas),
            "python_test_modules": len(python_tests),
            "rust_integration_test_files": len(rust_tests),
            "ailig_examples": len(examples),
            "python_tests": python_tests,
            "rust_tests": rust_tests,
            "examples": examples,
        },
        "versions": _version_summary(specifications, registries, schemas),
        "semantic_gaps": _semantic_gaps(),
        "summary": {
            "classification_counts": {
                classification: classification_counts[classification]
                for classification in ALLOWED_CLASSIFICATIONS
            },
            "classified_artifacts": len(specifications) + len(registries),
            "open_semantic_gaps": len(_semantic_gaps()),
            "promotion_state": "blocked",
        },
        "read_only": True,
    }
    return {**unsigned, "matrix_sha256": canonical_hash(unsigned)}


def validate_normative_matrix(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError("$", "normative matrix must be an object")
    rebuilt = build_normative_matrix()
    if value != rebuilt:
        raise ValidationError("$", "normative matrix does not match the live R1 inventory")
    return value


def _serialized(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or verify the AILIG R1 normative matrix")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="write the canonical evidence file")
    mode.add_argument("--check", action="store_true", help="verify the checked-in evidence file")
    parser.add_argument("--print", dest="print_matrix", action="store_true", help="print the complete matrix")
    args = parser.parse_args(argv)
    try:
        matrix = build_normative_matrix()
        expected = _serialized(matrix)
        if args.write:
            EVIDENCE_PATH.write_text(expected, encoding="utf-8", newline="\n")
        else:
            observed = EVIDENCE_PATH.read_text(encoding="utf-8")
            if observed != expected:
                raise ValidationError("$", "checked-in normative matrix is stale")
        if args.print_matrix:
            print(expected, end="")
        else:
            action = "wrote" if args.write else "verified"
            print(
                f"{action} {EVIDENCE_PATH.relative_to(ROOT).as_posix()} "
                f"sha256={matrix['matrix_sha256']} "
                f"artifacts={matrix['summary']['classified_artifacts']} "
                f"gaps={matrix['summary']['open_semantic_gaps']}"
            )
        return 0
    except (OSError, ValidationError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
