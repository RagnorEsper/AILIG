from __future__ import annotations

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from ailig.benchmark import run_benchmark
from ailig.differential import generate_cases, python_results
from ailig.registry import OPERATIONS, VALUE_TYPES, assert_schema_synced, load_registry
from ailig.validator import (
    ValidationError,
    canonical_bytes,
    canonical_hash,
    load_json,
    validate_corpus,
    validate_evidence,
    validate_module,
    validate_patch,
    validate_source_map,
    validate_store_recovery_plan,
    validate_store_usage,
    validate_store_quota_evaluation,
    validate_namespace_policy,
    validate_principal,
    validate_principal_proof,
    validate_principal_acceptance,
    validate_authorization_decision,
    validate_authorization_ticket,
    validate_authorization_record,
    validate_ticket_consumption,
    validate_simulated_effect,
    validate_read_effect,
    validate_effect_context,
    validate_effect_session_receipt,
    validate_effect_outcome,
    validate_retry_policy,
    validate_retry_plan,
    validate_idempotency_key,
    validate_idempotency_reservation,
    validate_idempotency_result,
    validate_mutation_plan,
    validate_mutation_state,
    validate_mutation_precondition_evidence,
    validate_mutation_commit_intent,
    validate_mutation_commit_outcome,
    validate_mutation_pending_action,
    validate_mutation_pending_inventory,
    validate_mutation_transcript,
    validate_mutation_transcript_receipt,
    validate_mutation_recovery_report,
    validate_mutation_recovery_inventory,
    validate_mutation_recovery_scan,
    validate_mutation_recovery_scan_session,
    validate_mutation_recovery_scan_record,
    validate_mutation_recovery_scan_selection,
    validate_mutation_recovery_decision,
    validate_mutation_recovery_simulation_plan,
    validate_mutation_recovery_simulation_receipt,
    validate_mutation_recovery_simulation_audit,
    validate_mutation_recovery_simulation_attestation,
    validate_mutation_recovery_audit_trust_policy,
    validate_mutation_recovery_audit_trust_evaluation,
    validate_mutation_recovery_audit_trust_session_receipt,
    validate_mutation_recovery_audit_trust_session_inventory,
    validate_mutation_recovery_audit_trust_session_evaluation,
    validate_mutation_recovery_audit_trust_evaluation_inventory,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_inventory,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_inventory,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_inventory,
    validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_selection,
    validate_resource_budget,
    validate_async_task,
    validate_executor_capacity,
    validate_task_admission,
    validate_task_schedule,
    validate_task_queue_entry,
    validate_task_queue_inventory,
    validate_task_queue_selection,
    validate_task_queue_claim,
    validate_task_queue_claim_inventory,
    validate_task_start_request,
    validate_task_backend_start_evidence,
    validate_task_running_receipt,
    validate_task_backend_start_attestation,
    validate_task_backend_trust_policy,
    validate_task_backend_trust_evaluation,
    validate_language_type_descriptor_0_3,
    validate_typed_module_interface_0_3,
)
from ailig.project_manifest_0_1 import validate_project_manifest_0_1
from ailig.project_test_0_1 import validate_project_test_case_0_1, validate_project_test_report_0_1
from ailig.project_test_0_2 import validate_project_test_report_0_2
from ailig.project_build_0_1 import validate_project_build_0_1
from ailig.project_manifest_0_2 import validate_project_manifest_0_2
from ailig.project_manifest_0_3 import validate_project_manifest_0_3
from ailig.project_lock_0_1 import validate_project_lock_0_1
from ailig.project_build_0_2 import validate_project_build_0_2
from ailig.project_build_0_3 import validate_project_build_0_3
from ailig.project_build_0_4 import validate_project_build_0_4
from ailig.typed_function_body_0_3 import validate_typed_function_body_0_3


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
SCHEMAS = ROOT / "schemas"


class CorpusTests(unittest.TestCase):
    def test_reference_corpus_has_no_expectation_failures(self) -> None:
        count, messages = validate_corpus(CORPUS)
        self.assertEqual(116, count)
        self.assertFalse([message for message in messages if message.startswith("FAIL")])

    def test_all_positive_examples_validate(self) -> None:
        validators = {
            "module": validate_module,
            "patch": validate_patch,
            "evidence": validate_evidence,
            "source-map": validate_source_map,
            "store-recovery-plan": validate_store_recovery_plan,
            "store-usage": validate_store_usage,
            "store-quota-evaluation": validate_store_quota_evaluation,
            "namespace-policy": validate_namespace_policy,
            "principal": validate_principal,
            "principal-proof": validate_principal_proof,
            "principal-acceptance": validate_principal_acceptance,
            "authorization-decision": validate_authorization_decision,
            "authorization-ticket": validate_authorization_ticket,
            "authorization-record": validate_authorization_record,
            "ticket-consumption": validate_ticket_consumption,
            "simulated-effect": validate_simulated_effect,
            "read-effect": validate_read_effect,
            "effect-context": validate_effect_context,
            "effect-session-receipt": validate_effect_session_receipt,
            "effect-outcome": validate_effect_outcome,
            "retry-policy": validate_retry_policy,
            "retry-plan": validate_retry_plan,
            "idempotency-key": validate_idempotency_key,
            "idempotency-reservation": validate_idempotency_reservation,
            "idempotency-result": validate_idempotency_result,
            "mutation-plan": validate_mutation_plan,
            "mutation-state": validate_mutation_state,
            "mutation-precondition-evidence": validate_mutation_precondition_evidence,
            "mutation-commit-intent": validate_mutation_commit_intent,
            "mutation-commit-outcome": validate_mutation_commit_outcome,
            "mutation-pending-action": validate_mutation_pending_action,
            "mutation-pending-inventory": validate_mutation_pending_inventory,
            "mutation-transcript": validate_mutation_transcript,
            "mutation-transcript-receipt": validate_mutation_transcript_receipt,
            "mutation-recovery-report": validate_mutation_recovery_report,
            "mutation-recovery-inventory": validate_mutation_recovery_inventory,
            "mutation-recovery-scan": validate_mutation_recovery_scan,
            "mutation-recovery-scan-session": validate_mutation_recovery_scan_session,
            "mutation-recovery-scan-record": validate_mutation_recovery_scan_record,
            "mutation-recovery-scan-selection": validate_mutation_recovery_scan_selection,
            "mutation-recovery-decision": validate_mutation_recovery_decision,
            "mutation-recovery-simulation-plan": validate_mutation_recovery_simulation_plan,
            "mutation-recovery-simulation-receipt": validate_mutation_recovery_simulation_receipt,
            "mutation-recovery-simulation-audit": validate_mutation_recovery_simulation_audit,
            "mutation-recovery-simulation-attestation": validate_mutation_recovery_simulation_attestation,
            "mutation-recovery-audit-trust-policy": validate_mutation_recovery_audit_trust_policy,
            "mutation-recovery-audit-trust-evaluation": validate_mutation_recovery_audit_trust_evaluation,
            "mutation-recovery-audit-trust-session-receipt": validate_mutation_recovery_audit_trust_session_receipt,
            "mutation-recovery-audit-trust-session-inventory": validate_mutation_recovery_audit_trust_session_inventory,
            "mutation-recovery-audit-trust-session-evaluation": validate_mutation_recovery_audit_trust_session_evaluation,
            "mutation-recovery-audit-trust-evaluation-inventory": validate_mutation_recovery_audit_trust_evaluation_inventory,
            "mutation-recovery-audit-trust-evaluation-checkpoint": validate_mutation_recovery_audit_trust_evaluation_checkpoint,
            "mutation-recovery-audit-trust-evaluation-checkpoint-transition": validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_inventory,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_inventory,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_inventory,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_selection,
            "resource-budget": validate_resource_budget,
            "async-task": validate_async_task,
            "executor-capacity": validate_executor_capacity,
            "task-admission": validate_task_admission,
            "task-schedule": validate_task_schedule,
            "task-queue-entry": validate_task_queue_entry,
            "task-queue-inventory": validate_task_queue_inventory,
            "task-queue-selection": validate_task_queue_selection,
            "task-queue-claim": validate_task_queue_claim,
            "task-queue-claim-inventory": validate_task_queue_claim_inventory,
            "task-start-request": validate_task_start_request,
            "task-backend-start-evidence": validate_task_backend_start_evidence,
            "task-running-receipt": validate_task_running_receipt,
            "task-backend-start-attestation": validate_task_backend_start_attestation,
            "task-backend-trust-policy": validate_task_backend_trust_policy,
            "task-backend-trust-evaluation": validate_task_backend_trust_evaluation,
            "project": validate_project_manifest_0_1,
            "test-case": validate_project_test_case_0_1,
            "test-report": validate_project_test_report_0_1,
            "test-report-v2": validate_project_test_report_0_2,
            "project-build": validate_project_build_0_1,
            "project-v2": validate_project_manifest_0_2,
            "project-v3": validate_project_manifest_0_3,
            "project-lock": validate_project_lock_0_1,
            "project-build-v2": validate_project_build_0_2,
            "project-build-v3": validate_project_build_0_3,
            "project-build-v4": validate_project_build_0_4,
            "language-type-descriptor-v3": validate_language_type_descriptor_0_3,
            "typed-module-interface-v3": validate_typed_module_interface_0_3,
            "typed-function-body-v3": validate_typed_function_body_0_3,
        }
        for path in sorted((CORPUS / "positive").glob("*.json")):
            with self.subTest(path=path.name):
                validators[path.name.split(".")[-2]](load_json(path))

    def test_all_negative_examples_are_rejected(self) -> None:
        validators = {
            "module": validate_module,
            "patch": validate_patch,
            "evidence": validate_evidence,
            "source-map": validate_source_map,
            "store-recovery-plan": validate_store_recovery_plan,
            "store-usage": validate_store_usage,
            "store-quota-evaluation": validate_store_quota_evaluation,
            "namespace-policy": validate_namespace_policy,
            "principal": validate_principal,
            "principal-proof": validate_principal_proof,
            "principal-acceptance": validate_principal_acceptance,
            "authorization-decision": validate_authorization_decision,
            "authorization-ticket": validate_authorization_ticket,
            "authorization-record": validate_authorization_record,
            "ticket-consumption": validate_ticket_consumption,
            "simulated-effect": validate_simulated_effect,
            "read-effect": validate_read_effect,
            "effect-context": validate_effect_context,
            "effect-session-receipt": validate_effect_session_receipt,
            "effect-outcome": validate_effect_outcome,
            "retry-policy": validate_retry_policy,
            "retry-plan": validate_retry_plan,
            "idempotency-key": validate_idempotency_key,
            "idempotency-reservation": validate_idempotency_reservation,
            "idempotency-result": validate_idempotency_result,
            "mutation-plan": validate_mutation_plan,
            "mutation-state": validate_mutation_state,
            "mutation-precondition-evidence": validate_mutation_precondition_evidence,
            "mutation-commit-intent": validate_mutation_commit_intent,
            "mutation-commit-outcome": validate_mutation_commit_outcome,
            "mutation-pending-action": validate_mutation_pending_action,
            "mutation-pending-inventory": validate_mutation_pending_inventory,
            "mutation-transcript": validate_mutation_transcript,
            "mutation-transcript-receipt": validate_mutation_transcript_receipt,
            "mutation-recovery-report": validate_mutation_recovery_report,
            "mutation-recovery-inventory": validate_mutation_recovery_inventory,
            "mutation-recovery-scan": validate_mutation_recovery_scan,
            "mutation-recovery-scan-session": validate_mutation_recovery_scan_session,
            "mutation-recovery-scan-record": validate_mutation_recovery_scan_record,
            "mutation-recovery-scan-selection": validate_mutation_recovery_scan_selection,
            "mutation-recovery-decision": validate_mutation_recovery_decision,
            "mutation-recovery-simulation-plan": validate_mutation_recovery_simulation_plan,
            "mutation-recovery-simulation-receipt": validate_mutation_recovery_simulation_receipt,
            "mutation-recovery-simulation-audit": validate_mutation_recovery_simulation_audit,
            "mutation-recovery-simulation-attestation": validate_mutation_recovery_simulation_attestation,
            "mutation-recovery-audit-trust-policy": validate_mutation_recovery_audit_trust_policy,
            "mutation-recovery-audit-trust-evaluation": validate_mutation_recovery_audit_trust_evaluation,
            "mutation-recovery-audit-trust-session-receipt": validate_mutation_recovery_audit_trust_session_receipt,
            "mutation-recovery-audit-trust-session-inventory": validate_mutation_recovery_audit_trust_session_inventory,
            "mutation-recovery-audit-trust-session-evaluation": validate_mutation_recovery_audit_trust_session_evaluation,
            "mutation-recovery-audit-trust-evaluation-inventory": validate_mutation_recovery_audit_trust_evaluation_inventory,
            "mutation-recovery-audit-trust-evaluation-checkpoint": validate_mutation_recovery_audit_trust_evaluation_checkpoint,
            "mutation-recovery-audit-trust-evaluation-checkpoint-transition": validate_mutation_recovery_audit_trust_evaluation_checkpoint_transition,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_inventory,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_selection,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_inventory,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_selection,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_inventory,
            "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection": validate_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_selection,
            "resource-budget": validate_resource_budget,
            "async-task": validate_async_task,
            "executor-capacity": validate_executor_capacity,
            "task-admission": validate_task_admission,
            "task-schedule": validate_task_schedule,
            "task-queue-entry": validate_task_queue_entry,
            "task-queue-inventory": validate_task_queue_inventory,
            "task-queue-selection": validate_task_queue_selection,
            "task-queue-claim": validate_task_queue_claim,
            "task-queue-claim-inventory": validate_task_queue_claim_inventory,
            "task-start-request": validate_task_start_request,
            "task-backend-start-evidence": validate_task_backend_start_evidence,
            "task-running-receipt": validate_task_running_receipt,
            "task-backend-start-attestation": validate_task_backend_start_attestation,
            "task-backend-trust-policy": validate_task_backend_trust_policy,
            "task-backend-trust-evaluation": validate_task_backend_trust_evaluation,
            "project": validate_project_manifest_0_1,
            "test-case": validate_project_test_case_0_1,
            "test-report": validate_project_test_report_0_1,
            "test-report-v2": validate_project_test_report_0_2,
            "project-build": validate_project_build_0_1,
            "project-v2": validate_project_manifest_0_2,
            "project-v3": validate_project_manifest_0_3,
            "project-lock": validate_project_lock_0_1,
            "project-build-v2": validate_project_build_0_2,
            "project-build-v3": validate_project_build_0_3,
            "project-build-v4": validate_project_build_0_4,
            "language-type-descriptor-v3": validate_language_type_descriptor_0_3,
            "typed-module-interface-v3": validate_typed_module_interface_0_3,
            "typed-function-body-v3": validate_typed_function_body_0_3,
        }
        for path in sorted((CORPUS / "negative").glob("*.json")):
            with self.subTest(path=path.name):
                with self.assertRaises(ValidationError):
                    validators[path.name.split(".")[-2]](load_json(path))


class CanonicalizationTests(unittest.TestCase):
    def test_object_key_order_does_not_change_hash(self) -> None:
        left = {"schema": "example", "value": 7, "nested": {"a": True, "b": None}}
        right = {"nested": {"b": None, "a": True}, "value": 7, "schema": "example"}
        self.assertEqual(canonical_bytes(left), canonical_bytes(right))
        self.assertEqual(canonical_hash(left), canonical_hash(right))

    def test_float_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "floating-point numbers are forbidden"):
            canonical_hash({"unsafe": 0.1})

    def test_unicode_is_canonical_utf8_not_ascii_escaped(self) -> None:
        self.assertIn("CDBOS".encode(), canonical_bytes({"nome": "CDBOS"}))
        self.assertIn("IA".encode(), canonical_bytes({"função": "IA"}))


class RegistryTests(unittest.TestCase):
    def test_registry_is_unique_and_schema_is_synchronized(self) -> None:
        registry = load_registry()
        self.assertEqual(set(registry["operations"]), set(OPERATIONS))
        self.assertEqual(set(registry["value_types"]), set(VALUE_TYPES))
        assert_schema_synced()


class PatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base = load_json(CORPUS / "positive" / "pure_add.module.json")
        self.patch = load_json(CORPUS / "positive" / "replace.patch.json")
        self.patch["base_hash"] = canonical_hash(self.base)

    def test_patch_accepts_exact_base(self) -> None:
        validate_patch(self.patch, self.base)

    def test_patch_rejects_stale_base(self) -> None:
        stale = deepcopy(self.base)
        stale["provenance"]["source"] = "changed"
        with self.assertRaisesRegex(ValidationError, "base hash mismatch"):
            validate_patch(self.patch, stale)

    def test_patch_rejects_missing_target(self) -> None:
        self.patch["changes"][0]["target"] = "does_not_exist"
        with self.assertRaisesRegex(ValidationError, "target does not exist"):
            validate_patch(self.patch, self.base)


class FormatTests(unittest.TestCase):
    def test_schema_documents_are_valid_json_with_unique_ids(self) -> None:
        identifiers: set[str] = set()
        paths = sorted(SCHEMAS.glob("*.schema.json"))
        self.assertEqual(232, len(paths))
        self.assertTrue({"ai-snapshot-0.4.schema.json", "ai-typed-patch-0.4.schema.json", "hosted-clock-artifact-0.4.schema.json", "hosted-clock-receipt-0.4.schema.json", "hosted-file-artifact-0.4.schema.json", "hosted-file-receipt-0.4.schema.json", "hosted-create-artifact-0.4.schema.json", "hosted-create-receipt-0.4.schema.json", "create-provider-request-0.4.schema.json", "create-provider-response-0.4.schema.json"}.issubset({path.name for path in paths}))
        for path in paths:
            with self.subTest(path=path.name):
                document = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual("https://json-schema.org/draft/2020-12/schema", document["$schema"])
                self.assertNotIn(document["$id"], identifiers)
                identifiers.add(document["$id"])

    def test_load_json_is_utf8(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unicode.json"
            path.write_text('{"nome":"função"}', encoding="utf-8")
            self.assertEqual("função", load_json(path)["nome"])


class BenchmarkTests(unittest.TestCase):
    def test_benchmark_exercises_complete_corpus(self) -> None:
        result = run_benchmark(CORPUS, iterations=2, warmup=0)
        self.assertEqual("ailig.benchmark/0.1", result["schema"])
        self.assertEqual(116, result["corpus"]["artifacts"])
        self.assertEqual(52, result["corpus"]["positive"])
        self.assertEqual(64, result["corpus"]["negative"])
        self.assertEqual(232, result["run"]["total_validations"])
        self.assertGreater(result["run"]["artifacts_per_second"], 0)


class DifferentialGeneratorTests(unittest.TestCase):
    def test_generated_campaign_is_stable_and_matches_python_expectations(self) -> None:
        cases = generate_cases()
        self.assertEqual(100, len(cases))
        self.assertEqual(100, len({case.name for case in cases}))
        self.assertEqual(20, sum(case.expected for case in cases))
        self.assertEqual(80, sum(not case.expected for case in cases))
        results = python_results(cases)
        self.assertTrue(all(results[case.name] == case.expected for case in cases))


if __name__ == "__main__":
    unittest.main()
