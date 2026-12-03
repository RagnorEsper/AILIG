from __future__ import annotations

import argparse
import hashlib
import json
import sys
import unittest
from pathlib import Path
from typing import Any, Iterable, Iterator

from ailig.ci_execution_evidence_0_1 import (
    SCHEMA as EXECUTION_EVIDENCE_SCHEMA,
    build_execution_evidence_0_1,
    validate_execution_evidence_0_1,
)
from ailig.validator import ValidationError


ROOT = Path(__file__).resolve().parent
TEST_ROOT = ROOT / "tests"
EVIDENCE_SCHEMA = "ailig.ci-conformance-shard-evidence/0.2"
GATE_SCHEMA = "ailig.ci-conformance-shard-gate/0.2"
INVENTORY_SCHEMA = "ailig.ci-conformance-inventory/0.1"
INTERNAL_CONTEXT_SCHEMA = "ailig.ci-conformance-internal-context/0.1"
INTERNAL_GATE_SCHEMA = "ailig.ci-internal-execution-evidence-gate/0.1"
_INTERNAL_CONTEXT_KEYS = {
    "schema",
    "repository",
    "commit_sha",
    "workflow",
    "workflow_run_id",
    "run_attempt",
    "workflow_status",
    "job_name",
    "job_status",
    "source_timestamp",
    "expected_artifact",
}
FIXED_WIDTH_LIVE_RUST_TEST_SHARDS = {
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_u8": 0,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_u16": 1,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_u32": 2,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_u64": 3,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_u128": 4,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_i8": 5,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_i16": 6,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_i32": 7,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_i64": 8,
    "ailig.tests.test_g_structured_parser_0_3.StructuredGParser03Tests.test_fixed_width_rust_parity_i128": 9,
}


def discover_test_modules() -> tuple[str, ...]:
    return tuple(
        f"ailig.tests.{path.stem}"
        for path in sorted(TEST_ROOT.glob("test_*.py"))
    )


def _flatten_suite(suite: unittest.TestSuite) -> Iterator[unittest.TestCase]:
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _flatten_suite(item)
        else:
            yield item


def discover_test_cases() -> tuple[unittest.TestCase, ...]:
    suite = unittest.defaultTestLoader.loadTestsFromNames(list(discover_test_modules()))
    unique: dict[str, unittest.TestCase] = {}
    for test in _flatten_suite(suite):
        test_id = test.id()
        previous = unique.get(test_id)
        if previous is None:
            unique[test_id] = test
            continue
        same_logical_test = (
            previous.__class__ is test.__class__
            and getattr(previous, "_testMethodName", None)
            == getattr(test, "_testMethodName", None)
        )
        if not same_logical_test:
            raise RuntimeError(f"colliding unittest id: {test_id}")
    return tuple(unique[test_id] for test_id in sorted(unique))


def discover_test_ids() -> tuple[str, ...]:
    return tuple(test.id() for test in discover_test_cases())


def inventory_sha256(test_ids: Iterable[str]) -> str:
    payload = json.dumps(
        list(test_ids),
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def shard_for_test_id(test_id: str, shard_count: int) -> int:
    if shard_count <= 0:
        raise ValueError("shard_count must be positive")
    pinned = FIXED_WIDTH_LIVE_RUST_TEST_SHARDS.get(test_id)
    if pinned is not None:
        if pinned >= shard_count:
            raise ValueError(
                f"shard_count {shard_count} is too small for pinned heavy test {test_id}"
            )
        return pinned
    digest = hashlib.sha256(test_id.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % shard_count


def selected_test_ids(shard_index: int, shard_count: int) -> tuple[str, ...]:
    if shard_index < 0 or shard_index >= shard_count:
        raise ValueError("shard_index must be within shard_count")
    return tuple(
        test_id
        for test_id in discover_test_ids()
        if shard_for_test_id(test_id, shard_count) == shard_index
    )


def selected_test_cases(shard_index: int, shard_count: int) -> tuple[unittest.TestCase, ...]:
    if shard_index < 0 or shard_index >= shard_count:
        raise ValueError("shard_index must be within shard_count")
    return tuple(
        test
        for test in discover_test_cases()
        if shard_for_test_id(test.id(), shard_count) == shard_index
    )


def _module_from_test_id(test_id: str) -> str:
    parts = test_id.rsplit(".", 2)
    return parts[0] if len(parts) == 3 else test_id


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )




def _sha256_path(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def python_conformance_artifact_name_0_1(
    platform: str,
    shard_index: int,
    run_attempt: int,
) -> str:
    if not isinstance(platform, str) or not platform:
        raise ValidationError("$.platform", "must be a non-empty string")
    if isinstance(shard_index, bool) or not isinstance(shard_index, int) or shard_index < 0:
        raise ValidationError("$.shard_index", "must be a non-negative integer")
    if isinstance(run_attempt, bool) or not isinstance(run_attempt, int) or run_attempt < 1:
        raise ValidationError("$.run_attempt", "must be a positive integer")
    return f"ailig-python-conformance-attempt-{run_attempt}-{platform}-{shard_index}"


def load_internal_execution_context_0_1(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"invalid internal execution context {path}: {error}") from error
    if not isinstance(value, dict) or set(value) != _INTERNAL_CONTEXT_KEYS:
        raise RuntimeError("internal execution context members differ from contract")
    if value.get("schema") != INTERNAL_CONTEXT_SCHEMA:
        raise RuntimeError("invalid internal execution context schema")
    return value


def build_internal_shard_execution_evidence_0_1(
    shard_evidence: dict[str, Any],
    *,
    shard_artifact_sha256: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    if shard_evidence.get("schema") != EVIDENCE_SCHEMA:
        raise ValidationError("$.shard_evidence.schema", "unsupported shard evidence schema")
    if shard_evidence.get("completed") is not True:
        raise ValidationError("$.shard_evidence.completed", "internal evidence requires a final shard")
    platform = shard_evidence.get("platform")
    shard_index = shard_evidence.get("shard_index")
    if not isinstance(platform, str) or not platform:
        raise ValidationError("$.shard_evidence.platform", "must be a non-empty string")
    if isinstance(shard_index, bool) or not isinstance(shard_index, int) or shard_index < 0:
        raise ValidationError("$.shard_evidence.shard_index", "must be a non-negative integer")
    if not isinstance(context, dict) or set(context) != _INTERNAL_CONTEXT_KEYS:
        raise ValidationError("$.context", "members differ from internal context contract")
    if context.get("schema") != INTERNAL_CONTEXT_SCHEMA:
        raise ValidationError("$.context.schema", "unsupported internal context schema")

    run_attempt = context.get("run_attempt")
    expected_artifact = python_conformance_artifact_name_0_1(
        platform,
        shard_index,
        run_attempt,
    )
    if context.get("expected_artifact") != expected_artifact:
        raise ValidationError(
            "$.context.expected_artifact",
            f"must be {expected_artifact}",
        )
    if context.get("job_status") not in {"in_progress", "completed"}:
        raise ValidationError(
            "$.context.job_status",
            "internal evidence requires an active or completed GitHub job",
        )

    failures = shard_evidence.get("failures")
    errors = shard_evidence.get("errors")
    successful = shard_evidence.get("successful")
    if (
        isinstance(failures, bool)
        or not isinstance(failures, int)
        or failures < 0
        or isinstance(errors, bool)
        or not isinstance(errors, int)
        or errors < 0
        or not isinstance(successful, bool)
    ):
        raise ValidationError("$.shard_evidence", "invalid final shard counters")

    if successful:
        if failures != 0 or errors != 0:
            raise ValidationError("$.shard_evidence", "successful shard has failures or errors")
        outcome = "success"
        failure_layer = None
        failure_reason = None
    elif errors > 0:
        outcome = "failure"
        failure_layer = "ailig-runtime"
        failure_reason = f"conformance shard completed with {errors} runtime error(s)"
    else:
        outcome = "failure"
        failure_layer = "ailig-semantic"
        failure_reason = f"conformance shard completed with {failures} semantic failure(s)"

    return build_execution_evidence_0_1(
        layer="internal",
        source="ailig-job",
        repository=context.get("repository"),
        commit_sha=context.get("commit_sha"),
        workflow=context.get("workflow"),
        workflow_run_id=context.get("workflow_run_id"),
        run_attempt=context.get("run_attempt"),
        workflow_status=context.get("workflow_status"),
        job_id=None,
        job_name=context.get("job_name"),
        job_status=context.get("job_status"),
        shard_id=f"{platform}:{shard_index}",
        expected_artifact=expected_artifact,
        execution_started=True,
        evidence_present=True,
        outcome=outcome,
        failure_layer=failure_layer,
        failure_reason=failure_reason,
        source_timestamp=context.get("source_timestamp"),
        evidence_artifact_sha256=shard_artifact_sha256,
    )


def write_internal_shard_execution_evidence_0_1(
    shard_evidence: dict[str, Any],
    *,
    shard_output: Path,
    context_file: Path,
    output: Path,
) -> None:
    context = load_internal_execution_context_0_1(context_file)
    value = build_internal_shard_execution_evidence_0_1(
        shard_evidence,
        shard_artifact_sha256=_sha256_path(shard_output),
        context=context,
    )
    _write_json(output, value)


def build_inventory(platform: str) -> dict:
    test_ids = discover_test_ids()
    modules = sorted({_module_from_test_id(test_id) for test_id in test_ids})
    return {
        "schema": INVENTORY_SCHEMA,
        "platform": platform,
        "inventory_sha256": inventory_sha256(test_ids),
        "module_count": len(modules),
        "test_count": len(test_ids),
        "modules": modules,
        "test_ids": list(test_ids),
    }


def write_inventory(platform: str, output: Path) -> int:
    _write_json(output, build_inventory(platform))
    return 0


def load_inventory(path: Path, platform: str) -> tuple[str, ...]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"invalid inventory file {path}: {error}") from error
    if value.get("schema") != INVENTORY_SCHEMA:
        raise RuntimeError("invalid conformance inventory schema")
    if value.get("platform") != platform:
        raise RuntimeError(
            f"inventory platform mismatch: expected {platform!r}, got {value.get('platform')!r}"
        )
    test_ids = value.get("test_ids")
    if not isinstance(test_ids, list) or not test_ids:
        raise RuntimeError("inventory has no test ids")
    if any(not isinstance(test_id, str) or not test_id for test_id in test_ids):
        raise RuntimeError("inventory contains invalid test id")
    if test_ids != sorted(test_ids) or len(test_ids) != len(set(test_ids)):
        raise RuntimeError("inventory test ids are not canonical and unique")
    if value.get("test_count") != len(test_ids):
        raise RuntimeError("inventory test count mismatch")
    observed_sha = inventory_sha256(test_ids)
    if value.get("inventory_sha256") != observed_sha:
        raise RuntimeError("inventory hash mismatch")
    modules = sorted({_module_from_test_id(test_id) for test_id in test_ids})
    if value.get("modules") != modules or value.get("module_count") != len(modules):
        raise RuntimeError("inventory module coverage mismatch")
    return tuple(test_ids)


def run_shard(
    shard_index: int,
    shard_count: int,
    platform: str,
    inventory_file: Path,
    output: Path,
    internal_context_file: Path | None = None,
    internal_evidence_output: Path | None = None,
) -> int:
    inventory = load_inventory(inventory_file, platform)
    test_ids = tuple(
        test_id
        for test_id in inventory
        if shard_for_test_id(test_id, shard_count) == shard_index
    )
    if not test_ids:
        raise RuntimeError(f"shard {shard_index} has no test cases")

    loaded_suite = unittest.defaultTestLoader.loadTestsFromNames(list(test_ids))
    tests = tuple(_flatten_suite(loaded_suite))
    loaded_ids = tuple(test.id() for test in tests)
    if loaded_ids != test_ids:
        raise RuntimeError(
            f"shard {shard_index} could not load frozen inventory exactly"
        )
    modules = tuple(sorted({_module_from_test_id(test_id) for test_id in test_ids}))
    suite = unittest.TestSuite(tests)
    planned = {
        "schema": EVIDENCE_SCHEMA,
        "platform": platform,
        "shard_index": shard_index,
        "shard_count": shard_count,
        "inventory_sha256": inventory_sha256(inventory),
        "module_count": len(modules),
        "test_count": len(test_ids),
        "modules": list(modules),
        "test_ids": list(test_ids),
        "tests_run": 0,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "skipped_tests": [],
        "successful": False,
        "completed": False,
    }
    _write_json(output, planned)

    result = unittest.TextTestRunner(verbosity=2).run(suite)
    evidence = dict(planned)
    evidence.update(
        {
            "tests_run": result.testsRun,
            "failures": len(result.failures),
            "errors": len(result.errors),
            "skipped": len(result.skipped),
            "skipped_tests": [
                {"test": str(test), "reason": reason}
                for test, reason in result.skipped
            ],
            "successful": result.wasSuccessful(),
            "completed": True,
        }
    )
    _write_json(output, evidence)
    if (internal_context_file is None) != (internal_evidence_output is None):
        raise RuntimeError(
            "internal context and internal evidence output must be supplied together"
        )
    if internal_context_file is not None and internal_evidence_output is not None:
        write_internal_shard_execution_evidence_0_1(
            evidence,
            shard_output=output,
            context_file=internal_context_file,
            output=internal_evidence_output,
        )
    return 0 if result.wasSuccessful() else 1


def verify_evidence(
    evidence_dir: Path,
    shard_count: int,
    platform: str,
    inventory_file: Path,
    output: Path,
) -> int:
    inventory = load_inventory(inventory_file, platform)
    expected_inventory_sha = inventory_sha256(inventory)
    evidence_files = sorted(evidence_dir.rglob("*.json"))
    records = []
    for path in evidence_files:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"invalid evidence file {path}: {error}") from error
        if value.get("schema") == EVIDENCE_SCHEMA:
            records.append(value)

    if len(records) != shard_count:
        raise RuntimeError(
            f"expected {shard_count} shard evidence files for {platform}, got {len(records)}"
        )

    by_index: dict[int, dict] = {}
    all_test_ids: list[str] = []
    tests_run = 0
    skipped = 0
    for record in records:
        index = record.get("shard_index")
        if not isinstance(index, int) or index < 0 or index >= shard_count:
            raise RuntimeError(f"invalid shard index: {index!r}")
        if index in by_index:
            raise RuntimeError(f"duplicate shard evidence for index {index}")
        by_index[index] = record

        if record.get("platform") != platform:
            raise RuntimeError(
                f"shard {index} platform mismatch: {record.get('platform')!r}"
            )
        if record.get("shard_count") != shard_count:
            raise RuntimeError(f"shard {index} count mismatch")
        if record.get("inventory_sha256") != expected_inventory_sha:
            raise RuntimeError(f"shard {index} inventory mismatch")
        if record.get("completed") is not True or record.get("successful") is not True:
            raise RuntimeError(f"shard {index} did not complete successfully")

        test_ids = record.get("test_ids")
        if not isinstance(test_ids, list) or not test_ids:
            raise RuntimeError(f"shard {index} has invalid test inventory")
        if record.get("test_count") != len(test_ids):
            raise RuntimeError(f"shard {index} test count mismatch")
        for test_id in test_ids:
            if shard_for_test_id(test_id, shard_count) != index:
                raise RuntimeError(f"test {test_id} assigned to wrong shard {index}")
        all_test_ids.extend(test_ids)

        tests_run += int(record.get("tests_run", 0))
        record_skipped = int(record.get("skipped", 0))
        skipped_tests = record.get("skipped_tests")
        if not isinstance(skipped_tests, list) or len(skipped_tests) != record_skipped:
            raise RuntimeError(f"shard {index} skipped-test evidence mismatch")
        for skipped_test in skipped_tests:
            if not isinstance(skipped_test, dict):
                raise RuntimeError(f"shard {index} has invalid skipped-test evidence")
            reason = str(skipped_test.get("reason", "")).lower()
            if "binary is not built" in reason or "rust validator has not been built" in reason:
                raise RuntimeError(
                    f"shard {index} skipped required Rust parity: {skipped_test}"
                )
        skipped += record_skipped

    if sorted(by_index) != list(range(shard_count)):
        raise RuntimeError("shard index set is incomplete")
    if len(all_test_ids) != len(set(all_test_ids)):
        raise RuntimeError("duplicate test case across shards")
    if tuple(sorted(all_test_ids)) != inventory:
        missing = sorted(set(inventory) - set(all_test_ids))
        extra = sorted(set(all_test_ids) - set(inventory))
        raise RuntimeError(f"test coverage mismatch; missing={missing}, extra={extra}")
    if tests_run != len(inventory):
        raise RuntimeError(
            f"executed test count mismatch: expected {len(inventory)}, got {tests_run}"
        )

    modules = sorted({_module_from_test_id(test_id) for test_id in inventory})
    gate = {
        "schema": GATE_SCHEMA,
        "platform": platform,
        "shard_count": shard_count,
        "inventory_sha256": expected_inventory_sha,
        "module_count": len(modules),
        "test_count": len(inventory),
        "tests_run": tests_run,
        "skipped": skipped,
        "successful": True,
    }
    _write_json(output, gate)
    return 0


def verify_internal_execution_evidence_0_1(
    internal_evidence_dir: Path,
    shard_evidence_dir: Path,
    shard_count: int,
    platform: str,
    repository: str,
    commit_sha: str,
    workflow: str,
    workflow_run_id: int,
    run_attempt: int,
    output: Path,
) -> int:
    if shard_count <= 0:
        raise RuntimeError("shard_count must be positive")

    internal_files = sorted(internal_evidence_dir.rglob("*.json"))
    if len(internal_files) != shard_count:
        raise RuntimeError(
            f"expected {shard_count} internal execution evidence files for "
            f"{platform}, got {len(internal_files)}"
        )

    semantic_files = sorted(shard_evidence_dir.rglob("*.json"))
    semantic_by_index: dict[int, tuple[dict[str, Any], Path]] = {}
    for path in semantic_files:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"invalid shard evidence file {path}: {error}") from error
        if value.get("schema") != EVIDENCE_SCHEMA:
            continue
        index = value.get("shard_index")
        if not isinstance(index, int) or isinstance(index, bool):
            raise RuntimeError(f"invalid semantic shard index: {index!r}")
        if index in semantic_by_index:
            raise RuntimeError(f"duplicate semantic shard evidence for index {index}")
        semantic_by_index[index] = (value, path)

    if sorted(semantic_by_index) != list(range(shard_count)):
        raise RuntimeError("semantic shard evidence set is incomplete")

    internal_by_index: dict[int, dict[str, Any]] = {}
    envelope_hashes: list[str] = []
    semantic_hashes: list[str] = []
    for path in internal_files:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError(f"invalid internal execution evidence file {path}: {error}") from error
        if raw.get("schema") != EXECUTION_EVIDENCE_SCHEMA:
            raise RuntimeError(f"unexpected internal execution evidence schema in {path}")
        try:
            record = validate_execution_evidence_0_1(raw)
        except ValidationError as error:
            raise RuntimeError(f"invalid internal execution evidence {path}: {error}") from error

        if record.get("layer") != "internal" or record.get("source") != "ailig-job":
            raise RuntimeError("execution evidence gate accepts internal AILIG evidence only")
        if record.get("repository") != repository:
            raise RuntimeError("internal execution evidence repository mismatch")
        if record.get("commit_sha") != commit_sha:
            raise RuntimeError("internal execution evidence commit mismatch")
        if record.get("workflow") != workflow:
            raise RuntimeError("internal execution evidence workflow mismatch")
        if record.get("workflow_run_id") != workflow_run_id:
            raise RuntimeError("internal execution evidence workflow run mismatch")
        if record.get("run_attempt") != run_attempt:
            raise RuntimeError("internal execution evidence run attempt mismatch")
        if record.get("execution_started") is not True:
            raise RuntimeError("internal execution evidence did not start")
        if record.get("evidence_present") is not True:
            raise RuntimeError("internal execution evidence artifact is absent")
        if record.get("outcome") != "success":
            raise RuntimeError(
                "internal execution evidence is not successful: "
                f"{record.get('failure_layer')}: {record.get('failure_reason')}"
            )

        shard_id = record.get("shard_id")
        prefix = f"{platform}:"
        if not isinstance(shard_id, str) or not shard_id.startswith(prefix):
            raise RuntimeError(f"invalid internal shard identity: {shard_id!r}")
        suffix = shard_id[len(prefix):]
        if not suffix.isdigit():
            raise RuntimeError(f"invalid internal shard identity: {shard_id!r}")
        index = int(suffix)
        if index < 0 or index >= shard_count:
            raise RuntimeError(f"internal shard index out of range: {index}")
        if index in internal_by_index:
            raise RuntimeError(f"duplicate internal execution evidence for shard {index}")

        expected_artifact = python_conformance_artifact_name_0_1(
            platform,
            index,
            run_attempt,
        )
        expected_job = f"python conformance ({platform}, shard {index})"
        if record.get("expected_artifact") != expected_artifact:
            raise RuntimeError(f"shard {index} expected artifact mismatch")
        if record.get("job_name") != expected_job:
            raise RuntimeError(f"shard {index} job identity mismatch")
        if record.get("job_id") is not None:
            raise RuntimeError(f"shard {index} internal job id must be null")

        semantic_record, semantic_path = semantic_by_index[index]
        if semantic_record.get("platform") != platform:
            raise RuntimeError(f"semantic shard {index} platform mismatch")
        if semantic_record.get("completed") is not True:
            raise RuntimeError(f"semantic shard {index} is incomplete")
        semantic_sha = _sha256_path(semantic_path)
        if record.get("evidence_artifact_sha256") != semantic_sha:
            raise RuntimeError(f"shard {index} semantic artifact hash mismatch")

        internal_by_index[index] = record
        envelope_hashes.append(record["envelope_sha256"])
        semantic_hashes.append(semantic_sha)

    if sorted(internal_by_index) != list(range(shard_count)):
        raise RuntimeError("internal execution evidence shard set is incomplete")

    gate = {
        "schema": INTERNAL_GATE_SCHEMA,
        "platform": platform,
        "shard_count": shard_count,
        "repository": repository,
        "commit_sha": commit_sha,
        "workflow": workflow,
        "workflow_run_id": workflow_run_id,
        "run_attempt": run_attempt,
        "envelope_sha256": envelope_hashes,
        "semantic_artifact_sha256": semantic_hashes,
        "successful": True,
    }
    _write_json(output, gate)
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Deterministic AILIG Python conformance sharding")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inventory = subparsers.add_parser("inventory")
    inventory.add_argument("--platform", required=True)
    inventory.add_argument("--output", type=Path, required=True)

    run = subparsers.add_parser("run")
    run.add_argument("--shard-index", type=int, required=True)
    run.add_argument("--shard-count", type=int, required=True)
    run.add_argument("--platform", required=True)
    run.add_argument("--inventory-file", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--internal-context-file", type=Path)
    run.add_argument("--internal-evidence-output", type=Path)

    verify = subparsers.add_parser("verify")
    verify.add_argument("--evidence-dir", type=Path, required=True)
    verify.add_argument("--shard-count", type=int, required=True)
    verify.add_argument("--platform", required=True)
    verify.add_argument("--inventory-file", type=Path, required=True)
    verify.add_argument("--output", type=Path, required=True)

    verify_internal = subparsers.add_parser("verify-internal")
    verify_internal.add_argument("--internal-evidence-dir", type=Path, required=True)
    verify_internal.add_argument("--shard-evidence-dir", type=Path, required=True)
    verify_internal.add_argument("--shard-count", type=int, required=True)
    verify_internal.add_argument("--platform", required=True)
    verify_internal.add_argument("--repository", required=True)
    verify_internal.add_argument("--commit-sha", required=True)
    verify_internal.add_argument("--workflow", required=True)
    verify_internal.add_argument("--workflow-run-id", type=int, required=True)
    verify_internal.add_argument("--run-attempt", type=int, required=True)
    verify_internal.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "inventory":
            return write_inventory(args.platform, args.output)
        if args.command == "run":
            return run_shard(
                args.shard_index,
                args.shard_count,
                args.platform,
                args.inventory_file,
                args.output,
                args.internal_context_file,
                args.internal_evidence_output,
            )
        if args.command == "verify":
            return verify_evidence(
                args.evidence_dir,
                args.shard_count,
                args.platform,
                args.inventory_file,
                args.output,
            )
        if args.command == "verify-internal":
            return verify_internal_execution_evidence_0_1(
                args.internal_evidence_dir,
                args.shard_evidence_dir,
                args.shard_count,
                args.platform,
                args.repository,
                args.commit_sha,
                args.workflow,
                args.workflow_run_id,
                args.run_attempt,
                args.output,
            )
    except (RuntimeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    raise AssertionError("unreachable")


if __name__ == "__main__":
    raise SystemExit(main())
