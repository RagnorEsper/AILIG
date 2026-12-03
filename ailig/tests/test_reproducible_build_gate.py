from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from ailig.ci_execution_evidence_0_1 import (
    PAIR_SCHEMA,
    build_execution_evidence_0_1,
    evaluate_required_pair_0_1,
    validate_execution_evidence_0_1,
)
from ailig.ci_github_execution_collector_0_1 import (
    collect_github_job_execution_evidence_0_1,
)
from ailig.ci_github_execution_gate_0_1 import (
    GATE_SCHEMA as LAYERED_GATE_SCHEMA,
    build_layered_python_platform_gate_0_1,
)
from ailig.conformance_shard import (
    EVIDENCE_SCHEMA as SHARD_EVIDENCE_SCHEMA,
    INTERNAL_CONTEXT_SCHEMA,
    INTERNAL_GATE_SCHEMA,
    build_internal_shard_execution_evidence_0_1,
    load_internal_execution_context_0_1,
    python_conformance_artifact_name_0_1,
    verify_internal_execution_evidence_0_1,
    write_internal_shard_execution_evidence_0_1,
)
from ailig.reproducible_build_gate import (
    BINARIES,
    WINDOWS_REPRO_LINK_ARG,
    _deterministic_environment,
    build_report,
)


ROOT = Path(__file__).resolve().parents[1]
EXECUTION_EVIDENCE_SCHEMA = ROOT / "ci" / "schemas" / "execution-evidence-0.1.schema.json"


def _execution_evidence(layer: str, **overrides: object) -> dict:
    values = {
        "layer": layer,
        "source": "github-api" if layer == "external" else "ailig-job",
        "repository": "gitdevia05/CDBOS-Parallel",
        "commit_sha": "a" * 40,
        "workflow": "AILIG conformance",
        "workflow_run_id": 123,
        "run_attempt": 1,
        "workflow_status": "completed",
        "job_id": 456 if layer == "external" else None,
        "job_name": "python conformance (ubuntu-24.04, shard 7)",
        "job_status": "completed",
        "shard_id": "ubuntu-24.04:7",
        "expected_artifact": "ailig-python-conformance-attempt-1-ubuntu-24.04-7",
        "execution_started": True,
        "evidence_present": True,
        "outcome": "success",
        "failure_layer": None,
        "failure_reason": None,
        "source_timestamp": "2026-10-10T15:24:30Z",
        "evidence_artifact_sha256": "b" * 64,
    }
    values.update(overrides)
    return build_execution_evidence_0_1(**values)


class CiExecutionEvidence01Tests(unittest.TestCase):
    def test_schema_accepts_completed_job_when_workflow_still_reports_queued(self) -> None:
        value = _execution_evidence("external", workflow_status="queued")
        schema = json.loads(EXECUTION_EVIDENCE_SCHEMA.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(value)
        self.assertEqual("queued", value["workflow_status"])
        self.assertEqual("completed", value["job_status"])
        self.assertTrue(validate_execution_evidence_0_1(value))

    def test_envelope_is_hash_bound(self) -> None:
        value = _execution_evidence("external")
        value["workflow_status"] = "queued"
        with self.assertRaisesRegex(ValueError, "canonical hash mismatch"):
            validate_execution_evidence_0_1(value)

    def test_prestart_infrastructure_failure_never_waives_internal_evidence(self) -> None:
        external = _execution_evidence(
            "external",
            job_id=None,
            workflow_status="queued",
            job_status="queued",
            execution_started=False,
            evidence_present=False,
            evidence_artifact_sha256=None,
            outcome="not-run",
            failure_layer="runner-provisioning",
            failure_reason="runner was never provisioned",
        )
        report = evaluate_required_pair_0_1(external, None)
        self.assertFalse(report["passed"])
        self.assertEqual("runner-provisioning", report["failure_layer"])

    def test_semantic_failure_remains_distinct_from_infrastructure_failure(self) -> None:
        external = _execution_evidence(
            "external",
            outcome="failure",
            failure_layer="ailig-semantic",
            failure_reason="semantic conformance failed",
        )
        internal = _execution_evidence(
            "internal",
            outcome="failure",
            failure_layer="ailig-semantic",
            failure_reason="char scalar mismatch",
        )
        report = evaluate_required_pair_0_1(external, internal)
        self.assertFalse(report["passed"])
        self.assertEqual("ailig-semantic", report["failure_layer"])
        self.assertEqual("char scalar mismatch", report["failure_reason"])

    def test_wrong_head_pair_fails_closed(self) -> None:
        external = _execution_evidence("external")
        internal = _execution_evidence("internal", commit_sha="c" * 40)
        report = evaluate_required_pair_0_1(external, internal)
        self.assertFalse(report["passed"])
        self.assertFalse(report["identity_match"])
        self.assertEqual("evidence-aggregation", report["failure_layer"])

    def test_exact_success_pair_passes_even_if_workflow_aggregate_is_stale(self) -> None:
        external = _execution_evidence("external", workflow_status="queued")
        internal = _execution_evidence("internal", workflow_status="queued")
        report = evaluate_required_pair_0_1(external, internal)
        self.assertTrue(report["passed"])
        self.assertTrue(report["identity_match"])

    def test_internal_success_can_be_emitted_before_github_job_completes(self) -> None:
        internal = _execution_evidence(
            "internal",
            workflow_status="in_progress",
            job_status="in_progress",
        )
        self.assertEqual("success", internal["outcome"])
        self.assertEqual("in_progress", internal["job_status"])

    def test_external_success_requires_completed_github_job(self) -> None:
        with self.assertRaisesRegex(ValueError, "completed job"):
            _execution_evidence(
                "external",
                workflow_status="in_progress",
                job_status="in_progress",
            )



class GithubExecutionCollector01Tests(unittest.TestCase):
    def run_payload(self, **overrides: object) -> dict:
        value = {
            "id": 123,
            "name": "AILIG conformance",
            "head_sha": "a" * 40,
            "run_attempt": 1,
            "status": "completed",
            "created_at": "2026-10-10T15:19:34Z",
            "updated_at": "2026-10-10T15:38:35Z",
            "repository": {"full_name": "gitdevia05/CDBOS-Parallel"},
        }
        value.update(overrides)
        return value

    def job_payload(self, **overrides: object) -> dict:
        value = {
            "id": 456,
            "name": "python conformance (ubuntu-24.04, shard 7)",
            "status": "completed",
            "conclusion": "success",
            "started_at": "2026-10-10T15:24:30Z",
            "completed_at": "2026-10-10T15:26:25Z",
            "steps": [
                {"name": "Set up job", "status": "completed", "conclusion": "success"},
                {
                    "name": "Run deterministic Python conformance shard",
                    "status": "completed",
                    "conclusion": "success",
                },
            ],
        }
        value.update(overrides)
        return value

    def collect(self, run: dict, job: dict, artifact_hash: str | None = "b" * 64) -> dict:
        return collect_github_job_execution_evidence_0_1(
            run,
            job,
            expected_artifact="ailig-python-conformance-ubuntu-24.04-7",
            execution_step_names=["Run deterministic Python conformance shard"],
            shard_id="ubuntu-24.04:7",
            evidence_artifact_sha256=artifact_hash,
        )

    def test_stale_queued_workflow_does_not_hide_completed_job(self) -> None:
        value = self.collect(self.run_payload(status="queued"), self.job_payload())
        self.assertEqual("queued", value["workflow_status"])
        self.assertEqual("completed", value["job_status"])
        self.assertTrue(value["execution_started"])
        self.assertEqual("success", value["outcome"])

    def test_zero_step_failure_is_runner_provisioning_and_not_run(self) -> None:
        value = self.collect(
            self.run_payload(status="completed"),
            self.job_payload(
                conclusion="failure",
                started_at=None,
                completed_at="2026-10-10T15:21:18Z",
                steps=[],
            ),
            artifact_hash=None,
        )
        self.assertFalse(value["execution_started"])
        self.assertEqual("not-run", value["outcome"])
        self.assertEqual("runner-provisioning", value["failure_layer"])

    def test_setup_failure_before_audited_step_is_toolchain_setup(self) -> None:
        value = self.collect(
            self.run_payload(),
            self.job_payload(
                conclusion="failure",
                steps=[
                    {"name": "Set up job", "status": "completed", "conclusion": "success"},
                    {"name": "Install dependencies", "status": "completed", "conclusion": "failure"},
                ],
            ),
            artifact_hash=None,
        )
        self.assertFalse(value["execution_started"])
        self.assertEqual("not-run", value["outcome"])
        self.assertEqual("toolchain-setup", value["failure_layer"])

    def test_audited_step_failure_records_runtime_layer_until_internal_classifies(self) -> None:
        value = self.collect(
            self.run_payload(),
            self.job_payload(
                conclusion="failure",
                steps=[
                    {"name": "Set up job", "status": "completed", "conclusion": "success"},
                    {
                        "name": "Run deterministic Python conformance shard",
                        "status": "completed",
                        "conclusion": "failure",
                    },
                ],
            ),
        )
        self.assertTrue(value["execution_started"])
        self.assertEqual("failure", value["outcome"])
        self.assertEqual("ailig-runtime", value["failure_layer"])

    def test_success_without_required_artifact_fails_closed(self) -> None:
        value = self.collect(self.run_payload(), self.job_payload(), artifact_hash=None)
        self.assertTrue(value["execution_started"])
        self.assertEqual("unknown", value["outcome"])
        self.assertEqual("evidence-aggregation", value["failure_layer"])
        report = evaluate_required_pair_0_1(value, None)
        self.assertFalse(report["passed"])

    def test_same_github_payload_is_deterministic(self) -> None:
        first = self.collect(self.run_payload(), self.job_payload())
        second = self.collect(self.run_payload(), self.job_payload())
        self.assertEqual(first, second)
        self.assertEqual(first["envelope_sha256"], second["envelope_sha256"])


class InternalShardExecutionEvidence01Tests(unittest.TestCase):
    def shard(self, **overrides: object) -> dict:
        value = {
            "schema": SHARD_EVIDENCE_SCHEMA,
            "platform": "ubuntu-24.04",
            "shard_index": 7,
            "shard_count": 16,
            "inventory_sha256": "d" * 64,
            "module_count": 1,
            "test_count": 1,
            "modules": ["ailig.tests.test_example"],
            "test_ids": ["ailig.tests.test_example.ExampleTests.test_value"],
            "tests_run": 1,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
            "skipped_tests": [],
            "successful": True,
            "completed": True,
        }
        value.update(overrides)
        return value

    def context(self, **overrides: object) -> dict:
        value = {
            "schema": INTERNAL_CONTEXT_SCHEMA,
            "repository": "gitdevia05/CDBOS-Parallel",
            "commit_sha": "a" * 40,
            "workflow": "AILIG conformance",
            "workflow_run_id": 123,
            "run_attempt": 1,
            "workflow_status": "in_progress",
            "job_name": "python conformance (ubuntu-24.04, shard 7)",
            "job_status": "in_progress",
            "source_timestamp": "2026-10-10T15:26:25Z",
            "expected_artifact": "ailig-python-conformance-attempt-1-ubuntu-24.04-7",
        }
        value.update(overrides)
        return value

    def test_successful_final_shard_builds_hash_bound_internal_evidence(self) -> None:
        value = build_internal_shard_execution_evidence_0_1(
            self.shard(),
            shard_artifact_sha256="b" * 64,
            context=self.context(),
        )
        self.assertEqual("internal", value["layer"])
        self.assertEqual("ailig-job", value["source"])
        self.assertEqual("ubuntu-24.04:7", value["shard_id"])
        self.assertEqual("b" * 64, value["evidence_artifact_sha256"])
        self.assertEqual("success", value["outcome"])
        self.assertIsNone(value["failure_layer"])

    def test_failed_assertion_is_semantic_but_runtime_error_is_runtime(self) -> None:
        semantic = build_internal_shard_execution_evidence_0_1(
            self.shard(successful=False, failures=1),
            shard_artifact_sha256="b" * 64,
            context=self.context(),
        )
        runtime = build_internal_shard_execution_evidence_0_1(
            self.shard(successful=False, errors=1),
            shard_artifact_sha256="b" * 64,
            context=self.context(),
        )
        self.assertEqual("ailig-semantic", semantic["failure_layer"])
        self.assertEqual("ailig-runtime", runtime["failure_layer"])

    def test_attempt_scoped_artifact_name_is_part_of_internal_identity(self) -> None:
        self.assertEqual(
            "ailig-python-conformance-attempt-2-ubuntu-24.04-7",
            python_conformance_artifact_name_0_1("ubuntu-24.04", 7, 2),
        )
        with self.assertRaisesRegex(ValueError, "expected_artifact"):
            build_internal_shard_execution_evidence_0_1(
                self.shard(),
                shard_artifact_sha256="b" * 64,
                context=self.context(
                    run_attempt=2,
                    expected_artifact="ailig-python-conformance-attempt-1-ubuntu-24.04-7",
                ),
            )

    def test_internal_context_rejects_wrong_expected_artifact(self) -> None:
        with self.assertRaisesRegex(ValueError, "expected_artifact"):
            build_internal_shard_execution_evidence_0_1(
                self.shard(),
                shard_artifact_sha256="b" * 64,
                context=self.context(expected_artifact="wrong"),
            )

    def test_incomplete_shard_cannot_emit_internal_evidence(self) -> None:
        with self.assertRaisesRegex(ValueError, "final shard"):
            build_internal_shard_execution_evidence_0_1(
                self.shard(completed=False),
                shard_artifact_sha256="b" * 64,
                context=self.context(),
            )

    def test_writer_hashes_exact_shard_artifact_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shard_path = root / "shard.json"
            context_path = root / "context.json"
            output_path = root / "internal.json"
            shard_path.write_text(
                json.dumps(self.shard(), indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            context_path.write_text(json.dumps(self.context()), encoding="utf-8")
            loaded = load_internal_execution_context_0_1(context_path)
            self.assertEqual(self.context(), loaded)
            write_internal_shard_execution_evidence_0_1(
                self.shard(),
                shard_output=shard_path,
                context_file=context_path,
                output=output_path,
            )
            value = json.loads(output_path.read_text(encoding="utf-8"))
            expected_hash = hashlib.sha256(shard_path.read_bytes()).hexdigest()
            self.assertEqual(expected_hash, value["evidence_artifact_sha256"])
            validate_execution_evidence_0_1(value)


class InternalExecutionEvidenceGate01Tests(unittest.TestCase):
    def shard_record(self, index: int) -> dict:
        return {
            "schema": SHARD_EVIDENCE_SCHEMA,
            "platform": "ubuntu-24.04",
            "shard_index": index,
            "shard_count": 2,
            "inventory_sha256": "d" * 64,
            "module_count": 1,
            "test_count": 1,
            "modules": [f"ailig.tests.test_{index}"],
            "test_ids": [f"ailig.tests.test_{index}.Tests.test_value"],
            "tests_run": 1,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
            "skipped_tests": [],
            "successful": True,
            "completed": True,
        }

    def write_fixture(
        self,
        root: Path,
        *,
        missing_internal: int | None = None,
        duplicate_internal: int | None = None,
        wrong_head: int | None = None,
        wrong_hash: int | None = None,
        stale_attempt: int | None = None,
    ) -> tuple[Path, Path]:
        semantic_dir = root / "semantic"
        internal_dir = root / "internal"
        semantic_dir.mkdir()
        internal_dir.mkdir()

        for index in range(2):
            semantic_path = semantic_dir / f"python-conformance-{index}.json"
            semantic_path.write_text(
                json.dumps(self.shard_record(index), indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            if index == missing_internal:
                continue
            semantic_sha = hashlib.sha256(semantic_path.read_bytes()).hexdigest()
            if index == wrong_hash:
                semantic_sha = "f" * 64
            internal = build_execution_evidence_0_1(
                layer="internal",
                source="ailig-job",
                repository="gitdevia05/CDBOS-Parallel",
                commit_sha=("c" * 40 if index == wrong_head else "a" * 40),
                workflow="AILIG conformance",
                workflow_run_id=123,
                run_attempt=(2 if index == stale_attempt else 1),
                workflow_status="in_progress",
                job_id=None,
                job_name=f"python conformance (ubuntu-24.04, shard {index})",
                job_status="in_progress",
                shard_id=f"ubuntu-24.04:{index}",
                expected_artifact=(
                    f"ailig-python-conformance-attempt-2-ubuntu-24.04-{index}"
                    if index == stale_attempt
                    else f"ailig-python-conformance-attempt-1-ubuntu-24.04-{index}"
                ),
                execution_started=True,
                evidence_present=True,
                outcome="success",
                failure_layer=None,
                failure_reason=None,
                source_timestamp="2026-10-10T15:24:30Z",
                evidence_artifact_sha256=semantic_sha,
            )
            (internal_dir / f"internal-{index}.json").write_text(
                json.dumps(internal, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            if index == duplicate_internal:
                (internal_dir / f"internal-{index}-duplicate.json").write_text(
                    json.dumps(internal, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
        return internal_dir, semantic_dir

    def verify(self, root: Path, **fixture_kwargs: object) -> dict:
        internal_dir, semantic_dir = self.write_fixture(root, **fixture_kwargs)
        output = root / "gate.json"
        verify_internal_execution_evidence_0_1(
            internal_dir,
            semantic_dir,
            2,
            "ubuntu-24.04",
            "gitdevia05/CDBOS-Parallel",
            "a" * 40,
            "AILIG conformance",
            123,
            1,
            output,
        )
        return json.loads(output.read_text(encoding="utf-8"))

    def test_exact_internal_set_and_semantic_hashes_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            gate = self.verify(Path(directory))
        self.assertEqual(INTERNAL_GATE_SCHEMA, gate["schema"])
        self.assertTrue(gate["successful"])
        self.assertEqual(2, len(gate["envelope_sha256"]))
        self.assertEqual(2, len(gate["semantic_artifact_sha256"]))

    def test_missing_internal_envelope_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "expected 2 internal"):
                self.verify(Path(directory), missing_internal=1)

    def test_duplicate_internal_envelope_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "expected 2 internal"):
                self.verify(Path(directory), duplicate_internal=1)

    def test_wrong_head_internal_envelope_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "commit mismatch"):
                self.verify(Path(directory), wrong_head=1)

    def test_stale_attempt_internal_envelope_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "run attempt mismatch"):
                self.verify(Path(directory), stale_attempt=1)

    def test_semantic_artifact_hash_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "artifact hash mismatch"):
                self.verify(Path(directory), wrong_hash=1)


class LayeredPythonPlatformGate01Tests(unittest.TestCase):
    def run_payload(self) -> dict:
        return {
            "id": 123,
            "name": "AILIG conformance",
            "head_sha": "a" * 40,
            "run_attempt": 1,
            "status": "in_progress",
            "created_at": "2026-10-10T15:19:34Z",
            "updated_at": "2026-10-10T15:38:35Z",
            "repository": {"full_name": "gitdevia05/CDBOS-Parallel"},
        }

    def job(self, index: int, *, failure_before_runner: bool = False) -> dict:
        if failure_before_runner:
            return {
                "id": 700 + index,
                "name": f"python conformance (ubuntu-24.04, shard {index})",
                "status": "completed",
                "conclusion": "failure",
                "started_at": None,
                "completed_at": "2026-10-10T15:20:00Z",
                "steps": [],
            }
        return {
            "id": 700 + index,
            "name": f"python conformance (ubuntu-24.04, shard {index})",
            "status": "completed",
            "conclusion": "success",
            "started_at": "2026-10-10T15:20:00Z",
            "completed_at": "2026-10-10T15:22:00Z",
            "steps": [
                {"name": "Set up job", "status": "completed", "conclusion": "success"},
                {
                    "name": "Run deterministic Python conformance shard",
                    "status": "completed",
                    "conclusion": "success",
                },
            ],
        }

    def write_inputs(
        self,
        root: Path,
        *,
        missing_internal: int | None = None,
        wrong_head: int | None = None,
        stale_attempt: int | None = None,
    ) -> tuple[Path, Path]:
        semantic_dir = root / "semantic"
        internal_dir = root / "internal"
        semantic_dir.mkdir()
        internal_dir.mkdir()
        for index in range(2):
            semantic = {
                "schema": SHARD_EVIDENCE_SCHEMA,
                "platform": "ubuntu-24.04",
                "shard_index": index,
                "shard_count": 2,
                "inventory_sha256": "d" * 64,
                "module_count": 1,
                "test_count": 1,
                "modules": [f"ailig.tests.test_{index}"],
                "test_ids": [f"ailig.tests.test_{index}.Tests.test_value"],
                "tests_run": 1,
                "failures": 0,
                "errors": 0,
                "skipped": 0,
                "skipped_tests": [],
                "successful": True,
                "completed": True,
            }
            semantic_path = semantic_dir / f"python-conformance-{index}.json"
            semantic_path.write_text(
                json.dumps(semantic, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            if index == missing_internal:
                continue
            semantic_sha = hashlib.sha256(semantic_path.read_bytes()).hexdigest()
            internal = build_execution_evidence_0_1(
                layer="internal",
                source="ailig-job",
                repository="gitdevia05/CDBOS-Parallel",
                commit_sha=("c" * 40 if index == wrong_head else "a" * 40),
                workflow="AILIG conformance",
                workflow_run_id=123,
                run_attempt=(2 if index == stale_attempt else 1),
                workflow_status="in_progress",
                job_id=None,
                job_name=f"python conformance (ubuntu-24.04, shard {index})",
                job_status="in_progress",
                shard_id=f"ubuntu-24.04:{index}",
                expected_artifact=(
                    f"ailig-python-conformance-attempt-2-ubuntu-24.04-{index}"
                    if index == stale_attempt
                    else f"ailig-python-conformance-attempt-1-ubuntu-24.04-{index}"
                ),
                execution_started=True,
                evidence_present=True,
                outcome="success",
                failure_layer=None,
                failure_reason=None,
                source_timestamp="2026-10-10T15:21:00Z",
                evidence_artifact_sha256=semantic_sha,
            )
            (internal_dir / f"internal-{index}.json").write_text(
                json.dumps(internal, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        return semantic_dir, internal_dir

    def execute(
        self,
        root: Path,
        jobs: list[dict],
        **input_kwargs: object,
    ) -> tuple[int, dict]:
        semantic_dir, internal_dir = self.write_inputs(root, **input_kwargs)
        output = root / "gate.json"
        code = build_layered_python_platform_gate_0_1(
            self.run_payload(),
            jobs,
            platform="ubuntu-24.04",
            shard_count=2,
            semantic_evidence_dir=semantic_dir,
            internal_evidence_dir=internal_dir,
            external_output_dir=root / "external",
            pair_output_dir=root / "pairs",
            output=output,
        )
        return code, json.loads(output.read_text(encoding="utf-8"))

    def test_exact_external_internal_pairs_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, gate = self.execute(root, [self.job(0), self.job(1)])
            self.assertEqual(0, code)
            self.assertEqual(LAYERED_GATE_SCHEMA, gate["schema"])
            self.assertTrue(gate["successful"])
            pairs = [
                json.loads(path.read_text(encoding="utf-8"))
                for path in sorted((root / "pairs").glob("*.json"))
            ]
            self.assertTrue(all(pair["schema"] == PAIR_SCHEMA for pair in pairs))
            self.assertTrue(all(pair["passed"] for pair in pairs))

    def test_runner_provisioning_failure_is_recorded_and_stays_red(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, gate = self.execute(
                root,
                [self.job(0), self.job(1, failure_before_runner=True)],
                missing_internal=1,
            )
            self.assertEqual(1, code)
            self.assertFalse(gate["successful"])
            pair = json.loads((root / "pairs" / "pair-1.json").read_text(encoding="utf-8"))
            external = json.loads(
                (root / "external" / "external-1.json").read_text(encoding="utf-8")
            )
            self.assertEqual("runner-provisioning", external["failure_layer"])
            self.assertEqual("runner-provisioning", pair["failure_layer"])
            self.assertFalse(pair["passed"])

    def test_wrong_head_internal_evidence_fails_join(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, gate = self.execute(
                root,
                [self.job(0), self.job(1)],
                wrong_head=1,
            )
            self.assertEqual(1, code)
            self.assertFalse(gate["successful"])
            pair = json.loads((root / "pairs" / "pair-1.json").read_text(encoding="utf-8"))
            self.assertEqual("evidence-aggregation", pair["failure_layer"])
            self.assertFalse(pair["identity_match"])

    def test_stale_attempt_internal_evidence_fails_join(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, gate = self.execute(
                root,
                [self.job(0), self.job(1)],
                stale_attempt=1,
            )
            self.assertEqual(1, code)
            self.assertFalse(gate["successful"])
            pair = json.loads((root / "pairs" / "pair-1.json").read_text(encoding="utf-8"))
            self.assertEqual("evidence-aggregation", pair["failure_layer"])
            self.assertFalse(pair["identity_match"])

    def test_missing_job_is_control_plane_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            code, gate = self.execute(root, [self.job(0)], missing_internal=1)
            self.assertEqual(1, code)
            self.assertFalse(gate["successful"])
            external = json.loads(
                (root / "external" / "external-1.json").read_text(encoding="utf-8")
            )
            self.assertEqual("control-plane", external["failure_layer"])
            self.assertFalse(external["execution_started"])


class ReproducibleBuildGateTests(unittest.TestCase):
    def test_matching_hashes_pass(self) -> None:
        hashes = {name: (str(index) * 64)[:64] for index, name in enumerate(BINARIES, start=1)}
        report = build_report(hashes, dict(hashes))
        self.assertTrue(report["passed"])
        self.assertEqual([], report["mismatches"])
        self.assertEqual(set(BINARIES), set(report["binaries"]))

    def test_mismatch_fails_closed(self) -> None:
        first = {"ailig-validator": "a" * 64, "ailig": "b" * 64}
        second = {"ailig-validator": "a" * 64, "ailig": "c" * 64}
        report = build_report(first, second)
        self.assertFalse(report["passed"])
        self.assertEqual("ailig", report["mismatches"][0]["binary"])

    def test_missing_binary_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "exactly the canonical"):
            build_report({"ailig": "a" * 64}, {"ailig": "a" * 64})

    def test_deterministic_environment_overrides_ambient_build_inputs(self) -> None:
        environment = _deterministic_environment(
            {"CARGO_INCREMENTAL": "1", "SOURCE_DATE_EPOCH": "999"},
            windows=False,
        )
        self.assertEqual("0", environment["CARGO_INCREMENTAL"])
        self.assertEqual("1", environment["SOURCE_DATE_EPOCH"])
        self.assertNotIn("RUSTFLAGS", environment)

    def test_windows_environment_enables_repro_linking_and_preserves_flags(self) -> None:
        environment = _deterministic_environment(
            {"RUSTFLAGS": "-C opt-level=3"},
            windows=True,
        )
        self.assertIn("-C opt-level=3", environment["RUSTFLAGS"])
        self.assertIn(WINDOWS_REPRO_LINK_ARG, environment["RUSTFLAGS"])
        self.assertEqual("0", environment["CARGO_INCREMENTAL"])
        self.assertEqual("1", environment["SOURCE_DATE_EPOCH"])

    def test_windows_environment_does_not_duplicate_repro_flag(self) -> None:
        environment = _deterministic_environment(
            {"RUSTFLAGS": WINDOWS_REPRO_LINK_ARG},
            windows=True,
        )
        self.assertEqual(WINDOWS_REPRO_LINK_ARG, environment["RUSTFLAGS"])


if __name__ == "__main__":
    unittest.main()
