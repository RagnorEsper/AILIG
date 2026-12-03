use ailig_validator::{
    API_VERSION, ArtifactKind, compile_g, compile_g_with_source_map, execute_pure,
    validate_artifact,
};
use serde_json::Value;

const SOURCE: &str = "ailig 0.1\nmodule tests.api\nprofile pure\nlet left:i32 = 20\nlet right:i32 = 22\nlet answer:i32 = arith.add left right\nreturn answer\n";
const EXPECTED_HASH: &str = "e0d2820031cae05b86c98bcf4d5bcc7fdd1ee6468ac803a554ea925c01690943";

#[test]
fn version_hash_and_execution_document_are_stable() {
    assert_eq!(API_VERSION, "ailig.rust-api/0.1");
    let module = compile_g(SOURCE, "external-test").expect("valid source");
    let validation = validate_artifact(ArtifactKind::Module, &module).expect("valid module");
    assert_eq!(validation.api, API_VERSION);
    assert_eq!(validation.kind, ArtifactKind::Module);
    assert_eq!(validation.canonical_sha256, EXPECTED_HASH);

    let execution = execute_pure(&module, None).expect("pure execution");
    assert_eq!(execution.api, API_VERSION);
    assert_eq!(execution.document["schema"], "ailig.execution/0.1");
    assert_eq!(execution.document["module_hash"], EXPECTED_HASH);
    assert_eq!(execution.document["entrypoint"], "return");
    assert_eq!(
        execution.document["result"],
        serde_json::json!({"type": "i32", "value": 42})
    );
    assert_eq!(execution.document["effects"], serde_json::json!([]));
}

#[test]
fn all_artifact_kinds_remain_supported() {
    let transcript: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/complete.mutation-transcript.json"
    ))
    .expect("mutation transcript fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::MutationTranscript, &transcript)
            .expect("valid mutation transcript")
            .kind,
        ArtifactKind::MutationTranscript
    );
    let pending_inventory: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/empty.mutation-pending-inventory.json"
    ))
    .expect("pending inventory fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::MutationPendingInventory, &pending_inventory)
            .expect("valid pending inventory")
            .kind,
        ArtifactKind::MutationPendingInventory
    );
    let pending_action: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/inspect.mutation-pending-action.json"
    ))
    .expect("pending action fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::MutationPendingAction, &pending_action)
            .expect("valid pending action")
            .kind,
        ArtifactKind::MutationPendingAction
    );
    let commit_intent: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/prepared.mutation-commit-intent.json"
    ))
    .expect("commit intent fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::MutationCommitIntent, &commit_intent)
            .expect("valid commit intent")
            .kind,
        ArtifactKind::MutationCommitIntent
    );
    let commit_outcome: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/simulated.mutation-commit-outcome.json"
    ))
    .expect("commit outcome fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::MutationCommitOutcome, &commit_outcome)
            .expect("valid commit outcome")
            .kind,
        ArtifactKind::MutationCommitOutcome
    );
    let precondition: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/matching.mutation-precondition-evidence.json"
    ))
    .expect("mutation precondition fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::MutationPreconditionEvidence, &precondition)
            .expect("valid mutation precondition evidence")
            .kind,
        ArtifactKind::MutationPreconditionEvidence
    );
    let mutation_state: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/planned.mutation-state.json"
    ))
    .expect("mutation state fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::MutationState, &mutation_state)
            .expect("valid mutation state")
            .kind,
        ArtifactKind::MutationState
    );
    let mutation: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/namespace_bind.mutation-plan.json"
    ))
    .expect("mutation plan fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::MutationPlan, &mutation)
            .expect("valid mutation plan")
            .kind,
        ArtifactKind::MutationPlan
    );
    let result: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/simulated.idempotency-result.json"
    ))
    .expect("idempotency result fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::IdempotencyResult, &result)
            .expect("valid idempotency result")
            .kind,
        ArtifactKind::IdempotencyResult
    );
    let reservation: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/valid.idempotency-reservation.json"
    ))
    .expect("idempotency reservation fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::IdempotencyReservation, &reservation)
            .expect("valid idempotency reservation")
            .kind,
        ArtifactKind::IdempotencyReservation
    );
    let key: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/namespace_bind.idempotency-key.json"
    ))
    .expect("idempotency key fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::IdempotencyKey, &key)
            .expect("valid idempotency key")
            .kind,
        ArtifactKind::IdempotencyKey
    );
    let retry_plan: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/transient.retry-plan.json"
    ))
    .expect("retry plan fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::RetryPlan, &retry_plan)
            .expect("valid retry plan")
            .kind,
        ArtifactKind::RetryPlan
    );
    let retry_policy: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/bounded.retry-policy.json"
    ))
    .expect("retry policy fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::RetryPolicy, &retry_policy)
            .expect("valid retry policy")
            .kind,
        ArtifactKind::RetryPolicy
    );
    let outcome: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/success.effect-outcome.json"
    ))
    .expect("effect outcome fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::EffectOutcome, &outcome)
            .expect("valid effect outcome")
            .kind,
        ArtifactKind::EffectOutcome
    );
    let session_receipt: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/basic.effect-session-receipt.json"
    ))
    .expect("session receipt fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::EffectSessionReceipt, &session_receipt)
            .expect("valid session receipt")
            .kind,
        ArtifactKind::EffectSessionReceipt
    );
    let patch: Value =
        serde_json::from_str(include_str!("../../corpus/positive/replace.patch.json"))
            .expect("patch fixture");
    let evidence: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/validated.evidence.json"
    ))
    .expect("evidence fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::Patch, &patch)
            .expect("valid patch")
            .kind,
        ArtifactKind::Patch
    );
    assert_eq!(
        validate_artifact(ArtifactKind::Evidence, &evidence)
            .expect("valid evidence")
            .kind,
        ArtifactKind::Evidence
    );
    let source_map = compile_g_with_source_map(SOURCE, "external-test")
        .expect("source map")
        .source_map
        .as_value();
    assert_eq!(
        validate_artifact(ArtifactKind::SourceMap, &source_map)
            .expect("valid source map")
            .kind,
        ArtifactKind::SourceMap
    );
    let recovery_plan: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/valid.store-recovery-plan.json"
    ))
    .expect("recovery plan fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::StoreRecoveryPlan, &recovery_plan)
            .expect("valid recovery plan")
            .kind,
        ArtifactKind::StoreRecoveryPlan
    );
    let usage: Value =
        serde_json::from_str(include_str!("../../corpus/positive/empty.store-usage.json"))
            .expect("usage fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::StoreUsage, &usage)
            .expect("valid store usage")
            .kind,
        ArtifactKind::StoreUsage
    );
    let quota: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/empty.store-quota-evaluation.json"
    ))
    .expect("quota fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::StoreQuotaEvaluation, &quota)
            .expect("valid quota evaluation")
            .kind,
        ArtifactKind::StoreQuotaEvaluation
    );
    let policy: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/basic.namespace-policy.json"
    ))
    .expect("policy fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::NamespacePolicy, &policy)
            .expect("valid namespace policy")
            .kind,
        ArtifactKind::NamespacePolicy
    );
    let principal: Value =
        serde_json::from_str(include_str!("../../corpus/positive/basic.principal.json"))
            .expect("principal fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::Principal, &principal)
            .expect("valid principal")
            .kind,
        ArtifactKind::Principal
    );
    let proof: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/valid.principal-proof.json"
    ))
    .expect("principal proof fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::PrincipalProof, &proof)
            .expect("valid principal proof")
            .kind,
        ArtifactKind::PrincipalProof
    );
    let acceptance: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/valid.principal-acceptance.json"
    ))
    .expect("acceptance fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::PrincipalAcceptance, &acceptance)
            .expect("valid principal acceptance")
            .kind,
        ArtifactKind::PrincipalAcceptance
    );
    let decision: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/allowed.authorization-decision.json"
    ))
    .expect("authorization fixture");
    assert_eq!(
        validate_artifact(ArtifactKind::AuthorizationDecision, &decision)
            .expect("valid authorization decision")
            .kind,
        ArtifactKind::AuthorizationDecision
    );
}

#[test]
fn error_phases_are_stable() {
    let invalid = serde_json::json!({"schema": "ailig.module/0.1"});
    let validation = validate_artifact(ArtifactKind::Module, &invalid).expect_err("invalid module");
    assert_eq!(
        (validation.api, validation.phase),
        (API_VERSION, "validation")
    );

    let effectful: Value = serde_json::from_str(include_str!(
        "../../corpus/positive/http_service.module.json"
    ))
    .expect("module fixture");
    let execution = execute_pure(&effectful, None).expect_err("non-pure module");
    assert_eq!(
        (execution.api, execution.phase),
        (API_VERSION, "pure-execution")
    );
}
