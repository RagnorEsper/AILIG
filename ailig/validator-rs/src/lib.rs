//! Reusable Rust bootstrap implementation of AILIG 0.1.
//!
//! The first stable public surface is [`compile_g`], which compiles the minimal
//! human-oriented AILIG-G form into canonical AILIG-CIR JSON.

pub mod ai_sdk_0_1;
mod api;
mod async_task;
mod authorization;
mod authorization_journal;
mod bounded_execution_outcome_0_3;
mod bounded_executor_0_3;
mod bounded_project_0_3;
mod bounded_runtime_artifact_0_3;
mod char_semantics_0_3;
mod check_source;
mod cir;
mod cir_0_2;
mod cir_executor_0_2;
mod cir_promotion_0_2;
mod cli;
mod content_store;
mod device_memory_0_4;
mod dma_memory_0_4;
mod effect_context;
mod effect_session;
mod execution_outcome_0_2;
mod executor_capacity;
mod flow_0_5;
pub mod flow_host_0_5;
mod g_ast;
mod g_bounded_parser_0_3;
mod g_bounded_source_map_0_3;
mod g_bounded_transaction_0_3;
mod g_epoch_0_4;
mod g_function_formatter_0_2;
mod g_function_parser_0_2;
mod g_function_transaction_0_2;
mod g_parser;
mod g_profile_0_4;
mod g_structured_link_outcome_0_3;
mod g_structured_linker_0_3;
mod g_structured_parser_0_3;
mod g_structured_source_map_0_3;
mod g_structured_transaction_0_3;
mod graph_order_0_4;
pub mod hosted_clock_0_4;
pub mod hosted_create_0_4;
pub mod hosted_create_provider_0_4;
pub mod hosted_create_store_0_4;
pub mod hosted_file_0_4;
mod idempotency;
mod idempotency_journal;
mod indirect_call_0_4;
mod language_type_registry_0_3;
mod linked_execution_requirements_0_2;
mod linked_executor_0_2;
mod linked_module_0_2;
mod memory_access_plan_0_3;
pub mod memory_cir_0_4;
pub mod memory_json_0_4;
mod memory_model_0_3;
pub mod memory_operations_0_4;
mod memory_program_0_3;
mod memory_stateful_program_0_4;
mod memory_value_program_0_3;
pub mod memory_values_0_4;
mod mmu_memory_0_4;
mod mutation_commit;
mod mutation_commit_journal;
mod mutation_pending_policy;
mod mutation_plan;
mod mutation_precondition;
mod mutation_recovery_audit_trust;
mod mutation_recovery_audit_trust_evaluation_checkpoint;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_journal;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_journal;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request_journal;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result;
mod mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result_journal;
mod mutation_recovery_audit_trust_evaluation_checkpoint_journal;
mod mutation_recovery_audit_trust_evaluation_checkpoint_transition;
mod mutation_recovery_audit_trust_evaluation_checkpoint_transition_journal;
mod mutation_recovery_audit_trust_evaluation_journal;
mod mutation_recovery_audit_trust_session;
mod mutation_recovery_audit_trust_session_journal;
mod mutation_recovery_decision;
mod mutation_recovery_inventory;
mod mutation_recovery_report;
mod mutation_recovery_scan;
mod mutation_recovery_scan_journal;
mod mutation_recovery_simulation_attestation;
mod mutation_recovery_simulation_audit;
mod mutation_recovery_simulation_audit_journal;
mod mutation_recovery_simulation_plan;
mod mutation_recovery_simulation_plan_journal;
mod mutation_recovery_simulation_receipt;
mod mutation_recovery_simulation_receipt_journal;
mod mutation_state;
mod mutation_state_journal;
mod mutation_transcript;
mod mutation_transcript_journal;
mod mutation_transcript_receipt_journal;
mod mutation_transcript_transaction;
pub mod physical_codec_0_4;
pub mod physical_layout_0_4;
mod principal_acceptor;
mod project_build_0_1;
mod project_build_0_2;
mod project_build_0_3;
mod project_build_0_4;
mod project_lock_0_1;
mod project_manifest_0_1;
mod project_manifest_0_2;
mod project_manifest_0_3;
mod project_test_0_1;
mod project_test_0_2;
pub mod provenance_memory_0_4;
mod pure_executor;
mod read_effect;
mod recursive_graph_0_4;
mod resource_budget;
mod result_value_0_3;
mod retry_plan;
pub mod semantic_ir;
mod simulated_effect;
mod source_alias_0_4;
mod structured_conditional_loop_0_4;
mod structured_control_flow_0_3;
mod structured_counted_loop_0_4;
mod structured_dependency_solver_0_4;
pub mod structured_epoch_0_4;
mod structured_linked_0_3;
mod structured_linked_outcome_0_3;
mod structured_memory_binding_0_3;
mod structured_memory_conditional_loop_0_4;
mod structured_memory_execution_0_3;
mod structured_memory_join_0_4;
mod structured_memory_loop_invariant_0_4;
mod structured_memory_schedule_0_4;
mod structured_memory_ssa_0_4;
mod structured_memory_unified_0_4;
mod structured_multi_project_0_3;
mod structured_package_store_0_3;
mod structured_project_0_3;
mod structured_project_cli_0_3;
mod structured_release_trust_0_4;
mod structured_resolved_project_0_4;
mod structured_runtime_artifact_0_3;
pub mod systems_integer_0_4;
mod task_admission;
mod task_backend_attestation;
mod task_backend_trust;
mod task_process_adoption;
mod task_process_adoption_trust;
mod task_process_outcome;
mod task_queue;
mod task_queue_claim;
mod task_queue_claim_inventory;
mod task_queue_inventory;
mod task_queue_selection;
mod task_running;
mod task_running_journals;
mod task_schedule;
mod task_start_request;
mod ticket_consumer;
mod ticket_verifier;
mod trusted_release_registry_store_0_4;
mod type_system_0_2;
mod type_system_0_3;
mod typed_function_body_0_2;
mod typed_function_body_0_3;
mod typed_module_0_2;
mod typed_module_0_3;
mod validator;

pub use api::{
    API_VERSION, ApiError, ArtifactKind, BundleManifest, CompilationBundleReceipt,
    CompilationReceipt, CompilationSourceMap, CompileExecutionError, CompileExecutionReceipt,
    ExecutionReceipt, SourceLocation, SourceMapEntry, ValidationReceipt, compile_and_execute_pure,
    compile_g_bundle, compile_g_with_source_map, execute_pure, validate_artifact,
    compile_g_dual_bundle, validate_compilation_bundle,
    validate_dual_compilation_bundle, validate_source_map_for_module,
};
pub use authorization::decide_authorization;
pub use async_task::build_async_task;
pub use authorization_journal::AuthorizationJournal;
pub use cli::run;
pub use cir_executor_0_2::execute_typed_function_body;
pub use char_semantics_0_3::{
    char_from_u32_0_3, char_to_u32_0_3, compare_char_0_3, is_unicode_scalar_0_3,
    validate_char_conformance_vectors_0_3, validate_char_value_0_3,
};
pub use cir_promotion_0_2::{
    build_cir_promotion_evaluation, validate_cir_promotion_evaluation,
};
pub use content_store::{
    ContentStore, RecoveryPlan, RecoveryReport, StoreError, StoreUsage, StoredCompilationBundle,
};
pub use effect_context::RootResolver;
pub use effect_session::EffectSession;
pub use executor_capacity::build_executor_capacity;
pub use execution_outcome_0_2::{
    execute_typed_function_body_outcome, validate_typed_execution_outcome,
};
pub use g_parser::{GDiagnostic, compile_g, compile_g_0_2};
pub use g_function_parser_0_2::{
    GFunctionDiagnostic, build_g_module_set_source_map_0_2, compile_g_function_0_2,
    compile_g_function_with_source_map_0_2, compile_g_module_set_0_2,
};
pub use g_function_formatter_0_2::{
    format_g_function_0_2, format_g_module_source_0_2, format_semantic_function_module_0_2,
};
pub use g_function_transaction_0_2::{
    GFunctionTransactionError, compile_link_execute_g_function_0_2,
    run_g_function_transaction_0_2, run_g_function_values_0_2,
    validate_g_function_transaction_0_2,
    validate_g_function_transaction_error_0_2, validate_g_function_transaction_result_0_2,
};
pub use idempotency::derive_idempotency_key;
pub use idempotency_journal::IdempotencyJournal;
pub use mutation_commit::{prepare_commit_intent, resolve_commit_intent};
pub use memory_model_0_3::{
    MEMORY_UNSAFE_OPERATIONS_0_3, validate_memory_model_0_3,
};
pub use memory_program_0_3::{
    MEMORY_TEMPORAL_OPERATIONS_0_3, execute_memory_program_0_3,
    validate_memory_execution_receipt_0_3, validate_memory_program_0_3,
};
pub use mutation_commit_journal::MutationCommitJournal;
pub use mutation_pending_policy::plan_pending_action;
pub use mutation_plan::plan_namespace_bind;
pub use mutation_precondition::{evaluate_mutation_precondition, prepare_commit_ready};
pub use mutation_recovery_audit_trust::{
    build_mutation_recovery_audit_trust_policy, evaluate_mutation_recovery_audit_trust,
};
pub use mutation_recovery_audit_trust_evaluation_checkpoint::checkpoint_mutation_recovery_audit_trust_evaluations;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain::derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt::{
    build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt,
    verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt,
};
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt_journal::MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptJournal;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification::verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection_verification_journal::MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationJournal;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request::build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result::audit_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request_journal::MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequestJournal;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_result_journal::MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResultJournal;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_journal::MutationRecoveryAuditTrustEvaluationCheckpointJournal;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_transition::build_mutation_recovery_audit_trust_evaluation_checkpoint_transition;
pub use mutation_recovery_audit_trust_evaluation_checkpoint_transition_journal::MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal;
pub use mutation_recovery_audit_trust_evaluation_journal::MutationRecoveryAuditTrustEvaluationJournal;
pub use mutation_recovery_audit_trust_session::MutationRecoveryAuditTrustSession;
pub use mutation_recovery_audit_trust_session_journal::MutationRecoveryAuditTrustSessionJournal;
pub use mutation_recovery_decision::decide_mutation_recovery;
pub use mutation_recovery_inventory::inspect_mutation_recovery_inventory;
pub use mutation_recovery_report::inspect_mutation_recovery;
pub use mutation_recovery_scan::{
    persist_mutation_recovery_scan_session, recovery_storage_fingerprint, scan_mutation_recovery,
    scan_mutation_recovery_with_retry,
};
pub use mutation_recovery_scan_journal::MutationRecoveryScanJournal;
pub use mutation_recovery_simulation_attestation::build_mutation_recovery_simulation_attestation;
pub use mutation_recovery_simulation_audit::{
    audit_mutation_recovery_simulation_receipts, persist_mutation_recovery_simulation_audit,
};
pub use mutation_recovery_simulation_audit_journal::MutationRecoverySimulationAuditJournal;
pub use mutation_recovery_simulation_plan::{
    persist_mutation_recovery_simulation_plan, plan_mutation_recovery_simulation,
};
pub use mutation_recovery_simulation_plan_journal::MutationRecoverySimulationPlanJournal;
pub use resource_budget::build_resource_budget;
pub use task_admission::{decide_scheduled_task_admission, decide_task_admission};
pub use task_schedule::build_task_schedule;
pub use task_queue::{TaskQueueJournal,build_task_queue_entry};
pub use task_queue_inventory::build_task_queue_inventory;
pub use task_queue_selection::select_task_queue_entry;
pub use task_queue_claim::{TaskQueueClaimJournal,build_task_queue_claim};
pub use task_queue_claim_inventory::build_task_queue_claim_inventory;
pub use task_start_request::build_task_start_request;
pub use task_running::{build_task_backend_start_evidence,build_task_running_receipt,build_trusted_task_running_receipt};
pub use task_running_journals::TaskRunningJournals;
pub use task_process_outcome::build_task_process_outcome;
pub use task_process_adoption::build_task_process_adoption_request;
pub use task_process_adoption_trust::{build_task_adopted_control_receipt,build_task_adopted_termination_intent,build_task_adopted_termination_receipt,build_task_adopted_termination_reconciliation,build_task_adopted_termination_resolution,build_task_process_adoption_attestation,build_task_process_adoption_inventory,build_task_process_adoption_inventory_diff,build_task_process_adoption_watchdog_acknowledgement,build_task_process_adoption_watchdog_backlog,build_task_process_adoption_watchdog_evaluation,evaluate_task_process_adoption_attestation};
pub use task_backend_attestation::build_task_backend_start_attestation;
pub use task_backend_trust::{build_task_backend_trust_policy,evaluate_task_backend_attestation};
pub use mutation_recovery_simulation_receipt::{
    build_mutation_recovery_simulation_receipt, persist_mutation_recovery_simulation_with_receipt,
};
pub use mutation_recovery_simulation_receipt_journal::MutationRecoverySimulationReceiptJournal;
pub use mutation_state::{
    advance_mutation_state, authorize_mutation_state, initial_mutation_state,
};
pub use mutation_state_journal::MutationStateJournal;
pub use mutation_transcript::{SimulatedMutationArtifacts, build_simulated_mutation_transcript};
pub use mutation_transcript_journal::MutationTranscriptJournal;
pub use mutation_transcript_receipt_journal::MutationTranscriptReceiptJournal;
pub use mutation_transcript_transaction::persist_simulated_mutation_transcript_from_journals;
pub use principal_acceptor::{AcceptanceError, PrincipalAcceptor};
pub use project_manifest_0_1::{build_project_manifest_0_1, validate_project_manifest_0_1};
pub use project_manifest_0_2::{build_project_manifest_0_2, validate_project_manifest_0_2};
pub use project_manifest_0_3::{build_project_manifest_0_3, validate_project_manifest_0_3};
pub use project_lock_0_1::{build_project_lock_0_1, requirement_matches_0_1, validate_project_lock_0_1};
pub use project_build_0_1::{
    build_project_build_0_1, execute_project_build_values_0_1, validate_project_build_0_1,
};
pub use project_build_0_2::{
    build_project_build_0_2, execute_project_build_values_0_2, validate_project_build_0_2,
};
pub use project_build_0_3::{
    build_project_build_0_3, execute_project_build_values_0_3, validate_project_build_0_3,
};
pub use project_build_0_4::{
    build_project_build_0_4, execute_project_build_values_0_4, validate_project_build_0_4,
};
pub use project_test_0_1::{build_project_test_case_0_1, run_project_tests_0_1, validate_project_test_case_0_1, validate_project_test_report_0_1};
pub use project_test_0_2::{
    run_project_tests_0_2, run_project_tests_0_3, run_project_tests_0_4,
    validate_project_test_report_0_2,
};
pub(crate) use pure_executor::execute_module;
pub use read_effect::{
    ReadEffectFailure, read_namespace, read_namespace_outcome, read_namespace_separated,
    read_namespace_with_context,
};
pub use retry_plan::plan_retry;
pub use simulated_effect::simulate_namespace_read;
pub use structured_control_flow_0_3::{
    STRUCTURED_OPERATIONS_0_3, build_structured_execution_limits_0_3,
    build_structured_execution_requirements_0_3,
    execute_structured_function_body_0_3,
    execute_structured_function_body_bounded_0_3,
    execute_structured_function_body_outcome_0_3,
    validate_structured_execution_limits_0_3,
    validate_structured_execution_outcome_0_3,
    validate_structured_function_body_0_3,
};
pub use structured_linked_0_3::{
    build_structured_linked_execution_requirements_0_3,
    execute_structured_linked_module_bounded_0_3,
    semantic_runtime_width_0_3,
    validate_structured_linked_execution_limits_0_3,
    validate_structured_linked_module_0_3,
};
pub use structured_linked_outcome_0_3::{execute_structured_linked_module_outcome_0_3,validate_structured_linked_execution_outcome_0_3};
pub use structured_project_0_3::{build_structured_project_manifest_0_3,validate_structured_project_manifest_0_3,build_structured_project_0_3,validate_structured_project_build_0_3,run_structured_project_tests_0_3};
pub use structured_multi_project_0_3::{build_locked_structured_project_0_3,validate_locked_structured_project_build_0_3,run_locked_structured_project_tests_0_3};
pub use structured_dependency_solver_0_4::{build_structured_package_release_0_4,validate_structured_package_release_0_4,solve_structured_package_lock_0_4,validate_structured_package_lock_0_4,flatten_structured_package_lock_0_4};
pub use structured_resolved_project_0_4::{build_resolved_structured_project_0_4,validate_resolved_structured_project_build_0_4,run_resolved_structured_project_tests_0_4,build_trusted_resolved_structured_project_0_4};
pub use structured_release_trust_0_4::{build_structured_release_trust_policy_0_4,validate_structured_release_trust_policy_0_4,build_structured_release_attestation_0_4,evaluate_structured_release_trust_0_4,build_trusted_structured_release_registry_0_4,validate_trusted_structured_release_registry_0_4,structured_release_trust_transition_statement_0_4,build_structured_release_trust_transition_0_4,validate_structured_release_trust_transition_0_4};
pub use trusted_release_registry_store_0_4::TrustedReleaseRegistryStore04;
pub use structured_runtime_artifact_0_3::{build_structured_runtime_artifact_0_3,validate_structured_runtime_artifact_0_3,execute_structured_runtime_artifact_0_3};
pub use structured_package_store_0_3::{StructuredPackageStore03,build_structured_package_lock_0_3,validate_structured_package_lock_0_3,resolve_structured_package_lock_0_3};
pub use structured_memory_binding_0_3::validate_structured_memory_binding_0_3;
pub use structured_memory_execution_0_3::{
    execute_structured_memory_plan_0_3, validate_structured_memory_execution_plan_0_3,
};
pub use structured_memory_schedule_0_4::{
    build_structured_memory_schedule_0_4, execute_structured_memory_schedule_0_4,
    select_structured_memory_operations_0_4, validate_structured_memory_schedule_0_4,
};
pub use structured_memory_unified_0_4::{validate_structured_memory_unified_plan_0_4,execute_structured_memory_unified_plan_0_4};
pub use structured_memory_ssa_0_4::{
    execute_structured_memory_ssa_plan_0_4, validate_structured_memory_ssa_plan_0_4,
};
pub use structured_memory_join_0_4::prove_structured_memory_joins_0_4;
pub use structured_counted_loop_0_4::{
    execute_structured_counted_loop_plan_0_4, validate_structured_counted_loop_plan_0_4,
};
pub use structured_conditional_loop_0_4::{
    execute_structured_conditional_loop_plan_0_4,
    validate_structured_conditional_loop_plan_0_4,
};
pub use structured_memory_loop_invariant_0_4::{
    prove_structured_memory_loop_invariant_0_4,
    validate_structured_memory_loop_invariant_plan_0_4,
};
pub use structured_memory_conditional_loop_0_4::{
    execute_structured_memory_conditional_loop_plan_0_4,
    validate_structured_memory_conditional_loop_plan_0_4,
};
pub use memory_stateful_program_0_4::{
    execute_memory_stateful_program_0_4, execute_memory_stateful_value_program_0_4,
    validate_memory_stateful_program_0_4, validate_memory_stateful_value_program_0_4,
};
pub use ticket_consumer::TicketConsumer;
pub use ticket_verifier::TicketVerifier;
pub use type_system_0_2::build_language_type_descriptor;
pub use type_system_0_3::{build_language_type_descriptor_0_3, validate_language_type_descriptor_0_3};
pub use language_type_registry_0_3::validate_language_type_registry_0_3;
pub use result_value_0_3::{
    build_result_error_0_3, build_result_ok_0_3, match_result_0_3,
    validate_result_value_0_3, validate_typed_runtime_value_0_3,
};
pub use typed_module_0_3::{build_typed_module_interface_0_3, validate_typed_module_interface_0_3};
pub use typed_function_body_0_3::{build_typed_function_body_0_3, validate_typed_function_body_0_3};
pub use bounded_executor_0_3::{execute_typed_function_body_0_3, validate_bounded_execution_receipt_0_3};
pub use bounded_execution_outcome_0_3::{execute_typed_function_body_outcome_0_3, validate_bounded_execution_outcome_0_3};
pub use bounded_project_0_3::{build_bounded_project_0_3, execute_bounded_project_0_3, run_bounded_project_tests_0_3, validate_bounded_project_build_0_3, validate_bounded_project_manifest_0_3};
pub use bounded_runtime_artifact_0_3::{build_bounded_runtime_artifact_0_3, execute_bounded_runtime_artifact_0_3, validate_bounded_runtime_artifact_0_3};
pub use g_bounded_parser_0_3::{BoundedDiagnostic, compile_g_bounded_0_3, format_g_bounded_0_3};
pub use g_bounded_source_map_0_3::{build_g_bounded_source_map_0_3, validate_g_bounded_source_map_0_3};
pub use g_bounded_transaction_0_3::{run_g_bounded_transaction_0_3, validate_g_bounded_transaction_0_3};
pub use g_structured_parser_0_3::{compile_g_structured_0_3,format_g_structured_0_3};
pub use g_structured_source_map_0_3::{build_g_structured_source_map_0_3,validate_g_structured_source_map_0_3};
pub use g_structured_linker_0_3::link_g_structured_packages_0_3;
pub use g_structured_link_outcome_0_3::{link_g_structured_packages_outcome_0_3,validate_g_structured_package_link_outcome_0_3};
pub use g_structured_transaction_0_3::{
    run_g_structured_transaction_0_3, run_g_structured_transactions_0_3,
    validate_g_structured_transaction_0_3,
};
pub use typed_function_body_0_2::build_typed_function_body;
pub use typed_module_0_2::build_typed_module_interface;
pub use memory_access_plan_0_3::validate_memory_access_plan_0_3;
pub use memory_value_program_0_3::{
    execute_memory_value_program_0_3, validate_memory_value_program_0_3,
};
pub use cir_0_2::encode_function_module_0_2;
pub use semantic_ir::decode_semantic_function_module;
pub use linked_module_0_2::{build_linked_module_0_2, validate_linked_module_0_2};
pub use linked_executor_0_2::{
    build_linked_execution_limits_0_2, execute_linked_module_0_2,
    execute_linked_module_outcome_0_2, validate_linked_execution_limits_0_2,
    validate_linked_execution_outcome_0_2, validate_linked_execution_receipt_0_2,
};
pub use linked_execution_requirements_0_2::{
    build_linked_execution_requirements_0_2,
    validate_linked_execution_requirements_0_2,
};
pub(crate) use validator::{
    array, canonical_hash, member, object, registry_rule, string, validate,
    validate_bundle_manifest, validate_evidence, validate_module_impl, validate_patch,
    validate_source_map, validate_store_quota_evaluation, validate_store_recovery_plan,
    validate_store_usage,
};

use serde_json::Value;
#[cfg(test)]
use serde_json::json;

type Result<T> = std::result::Result<T, String>;

/// Entry used by the external libFuzzer harness. Invalid bytes and invalid AILIG are
/// normal inputs; panics, sanitizer findings and hangs are the properties under test.
pub fn fuzz_input(data: &[u8]) {
    let Ok(value) = serde_json::from_slice::<Value>(data) else {
        return;
    };
    let _ = canonical_hash(&value);
    let Some(schema) = value.get("schema").and_then(Value::as_str) else {
        return;
    };
    match schema {
        "ailig.module/0.1" => {
            if validate_module_impl(&value).is_ok() {
                let _ = execute_module(&value, None);
            }
        }
        "ailig.patch/0.1" => {
            let _ = validate_patch(&value);
        }
        "ailig.evidence/0.1" => {
            let _ = validate_evidence(&value);
        }
        "ailig.structured-function-body/0.3" => {
            let _ = validate_structured_function_body_0_3(&value);
        }
        "ailig.structured-linked-module/0.3" => {
            let _ = validate_structured_linked_module_0_3(&value);
        }
        "ailig.memory-model/0.3" => {
            let _ = validate_memory_model_0_3(&value);
        }
        "ailig.memory-program/0.3" => {
            let _ = validate_memory_program_0_3(&value);
        }
        "ailig.memory-stateful-program/0.4" => {
            let _ = validate_memory_stateful_program_0_4(&value);
        }
        "ailig.memory-stateful-value-program/0.4" => {
            let _ = validate_memory_stateful_value_program_0_4(&value);
        }
        "ailig.memory-access-plan/0.3" => {
            let _ = validate_memory_access_plan_0_3(&value);
        }
        "ailig.structured-memory-binding/0.3" => {
            let _ = validate_structured_memory_binding_0_3(&value);
        }
        "ailig.memory-value-program/0.3" => {
            let _ = validate_memory_value_program_0_3(&value);
        }
        "ailig.structured-memory-execution-plan/0.3" => {
            let _ = validate_structured_memory_execution_plan_0_3(&value);
        }
        _ => {}
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn canonical_hash_is_key_order_independent() {
        let left: Value = serde_json::from_str(r#"{"b":2,"a":1}"#).unwrap();
        let right: Value = serde_json::from_str(r#"{"a":1,"b":2}"#).unwrap();
        assert_eq!(
            canonical_hash(&left).unwrap(),
            canonical_hash(&right).unwrap()
        );
    }

    #[test]
    fn float_is_rejected() {
        assert!(canonical_hash(&json!({"unsafe": 0.1})).is_err());
    }

    #[test]
    fn canonical_hash_accepts_exact_i128_u128_and_rejects_noncanonical_numbers() {
        for source in [
            "170141183460469231731687303715884105727",
            "-170141183460469231731687303715884105728",
            "340282366920938463463374607431768211455",
        ] {
            let value: Value = serde_json::from_str(source).unwrap();
            assert!(canonical_hash(&value).is_ok(), "{source}");
        }
        for source in ["1.0", "1e0"] {
            let value: Value = serde_json::from_str(source).unwrap();
            assert!(canonical_hash(&value).is_err(), "{source}");
        }
    }

    #[test]
    fn executes_reference_pure_addition() {
        let module: Value =
            serde_json::from_str(include_str!("../../corpus/positive/pure_add.module.json"))
                .unwrap();
        let result = execute_module(&module, None).unwrap();
        assert_eq!(result["result"]["type"], "i64");
        assert_eq!(result["result"]["value"], 5);
        assert_eq!(result["trace"], json!(["left", "right", "sum", "return"]));
        assert_eq!(result["effects"], json!([]));
    }

    #[test]
    fn compiles_and_executes_minimal_g_example() {
        let module = compile_g(
            include_str!("../../examples/pure_choice.ailig"),
            "ailig/examples/pure_choice.ailig",
        )
        .unwrap();
        let result = execute_module(&module, None).unwrap();
        assert_eq!(result["result"], json!({"type": "i64", "value": 21}));
    }

    #[test]
    fn g_diagnostic_is_structured_and_located() {
        let source = "ailig 0.1\nmodule tests.invalid\nprofile pure\nlet sum:i64 = arith.add missing other\nreturn sum\n";
        let diagnostic = compile_g(source, "inline").unwrap_err();
        assert_eq!(diagnostic.code, "unknown_value");
        assert_eq!(diagnostic.line, 4);
        assert_eq!(diagnostic.column, Some(15));
        assert_eq!(diagnostic.end_column, Some(38));
        assert_eq!(diagnostic.as_value()["schema"], "ailig.diagnostic/0.1");
        assert_eq!(diagnostic.as_value()["phase"], "g-parse");
        assert_eq!(diagnostic.as_value()["column"], 15);
    }
}

pub mod soft_float_0_4;
pub mod soft_float_program_0_4;

pub mod ai_typed_patch_0_4;
mod float_bounded_0_4;

pub mod memory_execution_0_4;

pub mod g_memory_0_4;
