//! Minimal, versioned embedding API for AILIG tooling.

use serde_json::Value;
use std::error::Error;
use std::fmt::{Display, Formatter};

use crate::{
    GDiagnostic, canonical_hash,
    cir::PureModule,
    cir_0_2::encode_0_2,
    g_parser::{LoweredSource, compile_g_typed_with_map},
    pure_executor::{execute_module, execute_typed},
    validate, validate_bundle_manifest, validate_module_impl, validate_source_map,
};

/// Version of the Rust embedding API, independent from CIR schema versions.
pub const API_VERSION: &str = "ailig.rust-api/0.1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ArtifactKind {
    AsyncTask,
    ExecutorCapacity,
    TaskAdmission,
    TaskSchedule,
    TaskQueueEntry,
    TaskQueueInventory,
    TaskQueueSelection,
    TaskQueueClaim,
    TaskQueueClaimInventory,
    TaskStartRequest,
    TaskBackendStartEvidence,
    TaskRunningReceipt,
    TaskProcessOutcome,
    TaskProcessIdentity,
    TaskProcessReconciliation,
    TaskProcessAdoptionRequest,
    TaskProcessAdoptionEvidence,
    TaskProcessAdoptionAttestation,
    TaskProcessAdoptionTrustEvaluation,
    TaskAdoptedControlReceipt,
    TaskAdoptedTerminationReceipt,
    TaskAdoptedTerminationIntent,
    TaskAdoptedTerminationReconciliation,
    TaskAdoptedTerminationResolution,
    TaskProcessAdoptionInventory,
    TaskProcessAdoptionInventoryDiff,
    TaskProcessAdoptionWatchdogEvaluation,
    TaskProcessAdoptionWatchdogAcknowledgement,
    TaskProcessAdoptionWatchdogBacklog,
    TaskBackendStartAttestation,
    TaskBackendTrustPolicy,
    TaskBackendTrustEvaluation,
    Module,
    Patch,
    Evidence,
    SourceMap,
    BundleManifest,
    StoreRecoveryPlan,
    StoreUsage,
    StoreQuotaEvaluation,
    NamespacePolicy,
    Principal,
    PrincipalProof,
    PrincipalAcceptance,
    AuthorizationDecision,
    AuthorizationTicket,
    AuthorizationRecord,
    TicketConsumption,
    SimulatedEffect,
    ReadEffect,
    EffectContext,
    EffectSessionReceipt,
    EffectOutcome,
    RetryPolicy,
    RetryPlan,
    IdempotencyKey,
    IdempotencyReservation,
    IdempotencyResult,
    MutationPlan,
    MutationState,
    MutationPreconditionEvidence,
    MutationCommitIntent,
    MutationCommitOutcome,
    MutationPendingAction,
    MutationPendingInventory,
    MutationTranscript,
    MutationTranscriptReceipt,
    MutationRecoveryReport,
    MutationRecoveryInventory,
    MutationRecoveryScan,
    MutationRecoveryScanSession,
    MutationRecoveryScanRecord,
    MutationRecoveryScanSelection,
    MutationRecoveryDecision,
    MutationRecoverySimulationPlan,
    MutationRecoverySimulationReceipt,
    MutationRecoverySimulationAudit,
    MutationRecoverySimulationAttestation,
    MutationRecoveryAuditTrustPolicy,
    MutationRecoveryAuditTrustEvaluation,
    MutationRecoveryAuditTrustSessionReceipt,
    MutationRecoveryAuditTrustSessionInventory,
    MutationRecoveryAuditTrustSessionEvaluation,
    MutationRecoveryAuditTrustEvaluationInventory,
    MutationRecoveryAuditTrustEvaluationCheckpoint,
    MutationRecoveryAuditTrustEvaluationCheckpointTransition,
    MutationRecoveryAuditTrustEvaluationCheckpointChain,
    MutationRecoveryAuditTrustEvaluationCheckpointChainReceipt,
    MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptInventory,
    MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptSelection,
    MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerification,
    MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationInventory,
    MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationSelection,
    MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequest,
    MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResult,
    MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditInventory,
    MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditSelection,
    ResourceBudget,
    LanguageTypeDescriptor,
    TypedModuleInterface,
    TypedFunctionBody,
    TypedExecutionReceipt,
    GFunctionTransaction,
    GFunctionTransactionError,
    GFunctionTransactionResult,
    Project,
    ProjectBuild,
    TestCase,
    TestReport,
}

impl ArtifactKind {
    fn as_str(self) -> &'static str {
        match self {
            Self::AsyncTask => "async-task",
            Self::ExecutorCapacity => "executor-capacity",
            Self::TaskAdmission => "task-admission",
            Self::TaskSchedule => "task-schedule",
            Self::TaskQueueEntry => "task-queue-entry",
            Self::TaskQueueInventory => "task-queue-inventory",
            Self::TaskQueueSelection => "task-queue-selection",
            Self::TaskQueueClaim => "task-queue-claim",
            Self::TaskQueueClaimInventory => "task-queue-claim-inventory",
            Self::TaskStartRequest => "task-start-request",
            Self::TaskBackendStartEvidence => "task-backend-start-evidence",
            Self::TaskRunningReceipt => "task-running-receipt",
            Self::TaskProcessOutcome => "task-process-outcome",
            Self::TaskProcessIdentity => "task-process-identity",
            Self::TaskProcessReconciliation => "task-process-reconciliation",
            Self::TaskProcessAdoptionRequest => "task-process-adoption-request",
            Self::TaskProcessAdoptionEvidence => "task-process-adoption-evidence",
            Self::TaskProcessAdoptionAttestation => "task-process-adoption-attestation",
            Self::TaskProcessAdoptionTrustEvaluation => "task-process-adoption-trust-evaluation",
            Self::TaskAdoptedControlReceipt => "task-adopted-control-receipt",
            Self::TaskAdoptedTerminationReceipt => "task-adopted-termination-receipt",
            Self::TaskAdoptedTerminationIntent => "task-adopted-termination-intent",
            Self::TaskAdoptedTerminationReconciliation => "task-adopted-termination-reconciliation",
            Self::TaskAdoptedTerminationResolution => "task-adopted-termination-resolution",
            Self::TaskProcessAdoptionInventory => "task-process-adoption-inventory",
            Self::TaskProcessAdoptionInventoryDiff => "task-process-adoption-inventory-diff",
            Self::TaskProcessAdoptionWatchdogEvaluation => "task-process-adoption-watchdog-evaluation",
            Self::TaskProcessAdoptionWatchdogAcknowledgement => "task-process-adoption-watchdog-acknowledgement",
            Self::TaskProcessAdoptionWatchdogBacklog => "task-process-adoption-watchdog-backlog",
            Self::TaskBackendStartAttestation => "task-backend-start-attestation",
            Self::TaskBackendTrustPolicy => "task-backend-trust-policy",
            Self::TaskBackendTrustEvaluation => "task-backend-trust-evaluation",
            Self::Module => "module",
            Self::Patch => "patch",
            Self::Evidence => "evidence",
            Self::SourceMap => "source-map",
            Self::BundleManifest => "bundle-manifest",
            Self::StoreRecoveryPlan => "store-recovery-plan",
            Self::StoreUsage => "store-usage",
            Self::StoreQuotaEvaluation => "store-quota-evaluation",
            Self::NamespacePolicy => "namespace-policy",
            Self::Principal => "principal",
            Self::PrincipalProof => "principal-proof",
            Self::PrincipalAcceptance => "principal-acceptance",
            Self::AuthorizationDecision => "authorization-decision",
            Self::AuthorizationTicket => "authorization-ticket",
            Self::AuthorizationRecord => "authorization-record",
            Self::TicketConsumption => "ticket-consumption",
            Self::SimulatedEffect => "simulated-effect",
            Self::ReadEffect => "read-effect",
            Self::EffectContext => "effect-context",
            Self::EffectSessionReceipt => "effect-session-receipt",
            Self::EffectOutcome => "effect-outcome",
            Self::RetryPolicy => "retry-policy",
            Self::RetryPlan => "retry-plan",
            Self::IdempotencyKey => "idempotency-key",
            Self::IdempotencyReservation => "idempotency-reservation",
            Self::IdempotencyResult => "idempotency-result",
            Self::MutationPlan => "mutation-plan",
            Self::MutationState => "mutation-state",
            Self::MutationPreconditionEvidence => "mutation-precondition-evidence",
            Self::MutationCommitIntent => "mutation-commit-intent",
            Self::MutationCommitOutcome => "mutation-commit-outcome",
            Self::MutationPendingAction => "mutation-pending-action",
            Self::MutationPendingInventory => "mutation-pending-inventory",
            Self::MutationTranscript => "mutation-transcript",
            Self::MutationTranscriptReceipt => "mutation-transcript-receipt",
            Self::MutationRecoveryReport => "mutation-recovery-report",
            Self::MutationRecoveryInventory => "mutation-recovery-inventory",
            Self::MutationRecoveryScan => "mutation-recovery-scan",
            Self::MutationRecoveryScanSession => "mutation-recovery-scan-session",
            Self::MutationRecoveryScanRecord => "mutation-recovery-scan-record",
            Self::MutationRecoveryScanSelection => "mutation-recovery-scan-selection",
            Self::MutationRecoveryDecision => "mutation-recovery-decision",
            Self::MutationRecoverySimulationPlan => "mutation-recovery-simulation-plan",
            Self::MutationRecoverySimulationReceipt => "mutation-recovery-simulation-receipt",
            Self::MutationRecoverySimulationAudit => "mutation-recovery-simulation-audit",
            Self::MutationRecoverySimulationAttestation => {
                "mutation-recovery-simulation-attestation"
            }
            Self::MutationRecoveryAuditTrustPolicy => "mutation-recovery-audit-trust-policy",
            Self::MutationRecoveryAuditTrustEvaluation => {
                "mutation-recovery-audit-trust-evaluation"
            }
            Self::MutationRecoveryAuditTrustSessionReceipt => {
                "mutation-recovery-audit-trust-session-receipt"
            }
            Self::MutationRecoveryAuditTrustSessionInventory => {
                "mutation-recovery-audit-trust-session-inventory"
            }
            Self::MutationRecoveryAuditTrustSessionEvaluation => {
                "mutation-recovery-audit-trust-session-evaluation"
            }
            Self::MutationRecoveryAuditTrustEvaluationInventory => {
                "mutation-recovery-audit-trust-evaluation-inventory"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpoint => {
                "mutation-recovery-audit-trust-evaluation-checkpoint"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointTransition => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-transition"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChain => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainReceipt => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptInventory => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-inventory"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainReceiptSelection => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerification => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationInventory => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-inventory"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainSelectionVerificationSelection => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditRequest => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditResult => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditInventory => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-inventory"
            }
            Self::MutationRecoveryAuditTrustEvaluationCheckpointChainVerificationAuditSelection => {
                "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-selection"
            }
            Self::ResourceBudget => "resource-budget",
            Self::LanguageTypeDescriptor => "language-type-descriptor",
            Self::TypedModuleInterface => "typed-module-interface",
            Self::TypedFunctionBody => "typed-function-body",
            Self::TypedExecutionReceipt => "typed-execution-receipt",
            Self::GFunctionTransaction => "g-function-transaction",
            Self::GFunctionTransactionError => "g-function-transaction-error",
            Self::GFunctionTransactionResult => "g-function-transaction-result",
            Self::Project => "project",
            Self::ProjectBuild => "project-build",
            Self::TestCase => "test-case",
            Self::TestReport => "test-report",
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ApiError {
    pub api: &'static str,
    pub phase: &'static str,
    pub message: String,
}

impl ApiError {
    fn new(phase: &'static str, message: String) -> Self {
        Self {
            api: API_VERSION,
            phase,
            message,
        }
    }
}

impl Display for ApiError {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{}: {}", self.phase, self.message)
    }
}

impl Error for ApiError {}

#[derive(Clone, Debug, PartialEq)]
pub enum CompileExecutionError {
    Compile(GDiagnostic),
    Api(ApiError),
}

impl Display for CompileExecutionError {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Compile(diagnostic) => write!(formatter, "g-parse: {}", diagnostic.message),
            Self::Api(error) => Display::fmt(error, formatter),
        }
    }
}

impl Error for CompileExecutionError {}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ValidationReceipt {
    pub api: &'static str,
    pub kind: ArtifactKind,
    pub canonical_sha256: String,
}

#[derive(Clone, Debug, PartialEq)]
pub struct ExecutionReceipt {
    pub api: &'static str,
    pub document: Value,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SourceLocation {
    pub line: usize,
    pub column: usize,
    pub end_column: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SourceMapEntry {
    pub operation_id: String,
    pub statement: SourceLocation,
    pub expression: Option<SourceLocation>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CompilationSourceMap {
    pub schema: &'static str,
    pub source: String,
    pub module_sha256: String,
    pub operations: Vec<SourceMapEntry>,
}

impl CompilationSourceMap {
    pub fn as_value(&self) -> Value {
        let operations = self
            .operations
            .iter()
            .map(|entry| {
                let mut value = serde_json::json!({
                    "operation_id": entry.operation_id,
                    "statement": location_value(entry.statement),
                });
                if let Some(expression) = entry.expression {
                    value["expression"] = location_value(expression);
                }
                value
            })
            .collect::<Vec<_>>();
        serde_json::json!({
            "schema": self.schema,
            "source": self.source,
            "module_sha256": self.module_sha256,
            "operations": operations,
        })
    }
}

fn location_value(location: SourceLocation) -> Value {
    serde_json::json!({
        "line": location.line,
        "column": location.column,
        "end_column": location.end_column,
    })
}

#[derive(Clone, Debug, PartialEq)]
pub struct CompilationReceipt {
    pub api: &'static str,
    pub module: Value,
    pub validation: ValidationReceipt,
    pub source_map: CompilationSourceMap,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BundleManifest {
    pub schema: &'static str,
    pub module_sha256: String,
    pub source_map_sha256: String,
}

impl BundleManifest {
    pub fn as_value(&self) -> Value {
        serde_json::json!({
            "schema": self.schema,
            "module_sha256": self.module_sha256,
            "source_map_sha256": self.source_map_sha256,
        })
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct CompilationBundleReceipt {
    pub api: &'static str,
    pub schema: &'static str,
    pub module: Value,
    pub source_map: CompilationSourceMap,
    pub manifest: BundleManifest,
    pub bundle_sha256: String,
}

#[derive(Clone, Debug, PartialEq)]
pub struct CompileExecutionReceipt {
    pub api: &'static str,
    pub module: Value,
    pub validation: ValidationReceipt,
    pub source_map: CompilationSourceMap,
    pub execution: ExecutionReceipt,
}

fn location(span: crate::g_ast::SourceSpan) -> SourceLocation {
    SourceLocation {
        line: span.line,
        column: span.column,
        end_column: span.end_column,
    }
}

fn source_map(
    source_name: &str,
    module_sha256: &str,
    lowered: Vec<LoweredSource>,
) -> CompilationSourceMap {
    CompilationSourceMap {
        schema: "ailig.source-map/0.1",
        source: source_name.to_owned(),
        module_sha256: module_sha256.to_owned(),
        operations: lowered
            .into_iter()
            .map(|entry| SourceMapEntry {
                operation_id: entry.operation_id,
                statement: location(entry.statement),
                expression: entry.expression.map(location),
            })
            .collect(),
    }
}

fn prepare_compilation(
    source: &str,
    source_name: &str,
) -> Result<(PureModule, CompilationReceipt), CompileExecutionError> {
    let typed = compile_g_typed_with_map(source).map_err(CompileExecutionError::Compile)?;
    let module = typed.module.to_json(source_name);
    validate_module_impl(&module)
        .map_err(|message| CompileExecutionError::Api(ApiError::new("validation", message)))?;
    let canonical_sha256 = canonical_hash(&module).map_err(|message| {
        CompileExecutionError::Api(ApiError::new("canonicalization", message))
    })?;
    let validation = ValidationReceipt {
        api: API_VERSION,
        kind: ArtifactKind::Module,
        canonical_sha256: canonical_sha256.clone(),
    };
    let map = source_map(source_name, &canonical_sha256, typed.source_map);
    Ok((
        typed.module,
        CompilationReceipt {
            api: API_VERSION,
            module,
            validation,
            source_map: map,
        },
    ))
}

/// Validate an artifact and return its canonical identity only on success.
pub fn validate_artifact(
    kind: ArtifactKind,
    artifact: &Value,
) -> Result<ValidationReceipt, ApiError> {
    if kind == ArtifactKind::GFunctionTransaction {
        crate::validate_g_function_transaction_0_2(artifact)
            .map_err(|message| ApiError::new("validation", message))?;
    } else if kind == ArtifactKind::GFunctionTransactionError {
        crate::validate_g_function_transaction_error_0_2(artifact)
            .map_err(|message| ApiError::new("validation", message))?;
    } else if kind == ArtifactKind::GFunctionTransactionResult {
        crate::validate_g_function_transaction_result_0_2(artifact)
            .map_err(|message| ApiError::new("validation", message))?;
    } else {
        validate(kind.as_str(), artifact)
            .map_err(|message| ApiError::new("validation", message))?;
    }
    let canonical_sha256 =
        canonical_hash(artifact).map_err(|message| ApiError::new("canonicalization", message))?;
    Ok(ValidationReceipt {
        api: API_VERSION,
        kind,
        canonical_sha256,
    })
}

/// Validate a source map structurally and require an exact binding to a module.
pub fn validate_source_map_for_module(
    source_map: &Value,
    module: &Value,
) -> Result<ValidationReceipt, ApiError> {
    validate_source_map(source_map, Some(module))
        .map_err(|message| ApiError::new("source-map-binding", message))?;
    let canonical_sha256 =
        canonical_hash(source_map).map_err(|message| ApiError::new("canonicalization", message))?;
    Ok(ValidationReceipt {
        api: API_VERSION,
        kind: ArtifactKind::SourceMap,
        canonical_sha256,
    })
}

/// Recalculate and verify every edge of a persisted compilation bundle.
pub fn validate_compilation_bundle(
    module: &Value,
    source_map: &Value,
    manifest: &Value,
    bundle_sha256: &str,
) -> Result<ValidationReceipt, ApiError> {
    validate_module_impl(module).map_err(|message| ApiError::new("bundle-binding", message))?;
    validate_source_map(source_map, Some(module))
        .map_err(|message| ApiError::new("bundle-binding", message))?;
    validate_bundle_manifest(manifest)
        .map_err(|message| ApiError::new("bundle-binding", message))?;
    let manifest_object = manifest
        .as_object()
        .ok_or_else(|| ApiError::new("bundle-binding", "manifest must be an object".into()))?;
    let module_hash =
        canonical_hash(module).map_err(|message| ApiError::new("canonicalization", message))?;
    let source_map_hash =
        canonical_hash(source_map).map_err(|message| ApiError::new("canonicalization", message))?;
    if manifest_object["module_sha256"] != module_hash {
        return Err(ApiError::new(
            "bundle-binding",
            "module identity mismatch".into(),
        ));
    }
    if manifest_object["source_map_sha256"] != source_map_hash {
        return Err(ApiError::new(
            "bundle-binding",
            "source map identity mismatch".into(),
        ));
    }
    let actual_bundle_hash =
        canonical_hash(manifest).map_err(|message| ApiError::new("canonicalization", message))?;
    if actual_bundle_hash != bundle_sha256 {
        return Err(ApiError::new(
            "bundle-binding",
            "bundle identity mismatch".into(),
        ));
    }
    Ok(ValidationReceipt {
        api: API_VERSION,
        kind: ArtifactKind::BundleManifest,
        canonical_sha256: actual_bundle_hash,
    })
}

/// Execute a validated pure module with deterministic, effect-free semantics.
pub fn execute_pure(
    module: &Value,
    entrypoint: Option<&str>,
) -> Result<ExecutionReceipt, ApiError> {
    let document = execute_module(module, entrypoint)
        .map_err(|message| ApiError::new("pure-execution", message))?;
    Ok(ExecutionReceipt {
        api: API_VERSION,
        document,
    })
}

/// Compile AILIG-G and return canonical CIR plus a separately hash-bound source map.
pub fn compile_g_with_source_map(
    source: &str,
    source_name: &str,
) -> Result<CompilationReceipt, CompileExecutionError> {
    prepare_compilation(source, source_name).map(|(_, receipt)| receipt)
}

/// Compile two separate artifacts and return a hash-addressed atomic bundle receipt.
pub fn compile_g_bundle(
    source: &str,
    source_name: &str,
) -> Result<CompilationBundleReceipt, CompileExecutionError> {
    let (_, compilation) = prepare_compilation(source, source_name)?;
    let source_map_sha256 =
        canonical_hash(&compilation.source_map.as_value()).map_err(|message| {
            CompileExecutionError::Api(ApiError::new("canonicalization", message))
        })?;
    let manifest = BundleManifest {
        schema: "ailig.bundle-manifest/0.1",
        module_sha256: compilation.validation.canonical_sha256,
        source_map_sha256,
    };
    let bundle_sha256 = canonical_hash(&manifest.as_value()).map_err(|message| {
        CompileExecutionError::Api(ApiError::new("canonicalization", message))
    })?;
    Ok(CompilationBundleReceipt {
        api: API_VERSION,
        schema: "ailig.compilation-bundle/0.1",
        module: compilation.module,
        source_map: compilation.source_map,
        manifest,
        bundle_sha256,
    })
}

/// Compile one semantic module into an atomically hash-bound CIR 0.1/0.2 bundle.
pub fn compile_g_dual_bundle(
    source: &str,
    source_name: &str,
) -> Result<Value, CompileExecutionError> {
    let (semantic, compilation) = prepare_compilation(source, source_name)?;
    let (typed_interface, typed_body) = encode_0_2(&semantic).map_err(|message| {
        CompileExecutionError::Api(ApiError::new("cir-0.2-emission", message))
    })?;
    let source_map = compilation.source_map.as_value();
    let manifest = serde_json::json!({
        "schema": "ailig.dual-bundle-manifest/0.2",
        "legacy_module_sha256": canonical_hash(&compilation.module)
            .map_err(|message| CompileExecutionError::Api(ApiError::new("canonicalization", message)))?,
        "typed_interface_sha256": canonical_hash(&typed_interface)
            .map_err(|message| CompileExecutionError::Api(ApiError::new("canonicalization", message)))?,
        "typed_body_sha256": canonical_hash(&typed_body)
            .map_err(|message| CompileExecutionError::Api(ApiError::new("canonicalization", message)))?,
        "source_map_sha256": canonical_hash(&source_map)
            .map_err(|message| CompileExecutionError::Api(ApiError::new("canonicalization", message)))?,
    });
    let bundle_sha256 = canonical_hash(&manifest).map_err(|message| {
        CompileExecutionError::Api(ApiError::new("canonicalization", message))
    })?;
    let bundle = serde_json::json!({
        "schema": "ailig.dual-compilation-bundle/0.2",
        "legacy_module": compilation.module,
        "typed_interface": typed_interface,
        "typed_body": typed_body,
        "source_map": source_map,
        "manifest": manifest,
        "bundle_sha256": bundle_sha256,
    });
    validate_dual_compilation_bundle(&bundle).map_err(CompileExecutionError::Api)?;
    Ok(bundle)
}

/// Recalculate every dual-bundle identity and verify all cross-artifact bindings.
pub fn validate_dual_compilation_bundle(bundle: &Value) -> Result<String, ApiError> {
    let root = bundle
        .as_object()
        .ok_or_else(|| ApiError::new("dual-bundle-binding", "bundle must be an object".into()))?;
    let expected = [
        "bundle_sha256",
        "legacy_module",
        "manifest",
        "schema",
        "source_map",
        "typed_body",
        "typed_interface",
    ];
    let mut actual = root.keys().map(String::as_str).collect::<Vec<_>>();
    actual.sort_unstable();
    if actual != expected || root["schema"] != "ailig.dual-compilation-bundle/0.2" {
        return Err(ApiError::new(
            "dual-bundle-binding",
            "invalid dual compilation bundle contract".into(),
        ));
    }
    let legacy = &root["legacy_module"];
    let interface = &root["typed_interface"];
    let body = &root["typed_body"];
    let source_map = &root["source_map"];
    validate_module_impl(legacy)
        .map_err(|message| ApiError::new("dual-bundle-binding", message))?;
    crate::typed_module_0_2::validate_typed_module_interface(interface)
        .map_err(|message| ApiError::new("dual-bundle-binding", message))?;
    crate::typed_function_body_0_2::validate_typed_function_body(body)
        .map_err(|message| ApiError::new("dual-bundle-binding", message))?;
    validate_source_map(source_map, Some(legacy))
        .map_err(|message| ApiError::new("dual-bundle-binding", message))?;
    if interface["module"] != legacy["module"] {
        return Err(ApiError::new(
            "dual-bundle-binding",
            "dual module identity mismatch".into(),
        ));
    }
    if body["interface"] != *interface {
        return Err(ApiError::new(
            "dual-bundle-binding",
            "typed interface binding mismatch".into(),
        ));
    }
    let manifest = root["manifest"]
        .as_object()
        .ok_or_else(|| ApiError::new("dual-bundle-binding", "manifest must be an object".into()))?;
    let expected_manifest = [
        "legacy_module_sha256",
        "schema",
        "source_map_sha256",
        "typed_body_sha256",
        "typed_interface_sha256",
    ];
    let mut actual_manifest = manifest.keys().map(String::as_str).collect::<Vec<_>>();
    actual_manifest.sort_unstable();
    if actual_manifest != expected_manifest
        || manifest["schema"] != "ailig.dual-bundle-manifest/0.2"
    {
        return Err(ApiError::new(
            "dual-bundle-binding",
            "invalid dual bundle manifest contract".into(),
        ));
    }
    for (name, artifact) in [
        ("legacy_module_sha256", legacy),
        ("typed_interface_sha256", interface),
        ("typed_body_sha256", body),
        ("source_map_sha256", source_map),
    ] {
        let identity = canonical_hash(artifact)
            .map_err(|message| ApiError::new("canonicalization", message))?;
        if manifest[name] != identity {
            return Err(ApiError::new(
                "dual-bundle-binding",
                format!("{name}: artifact identity mismatch"),
            ));
        }
    }
    let identity = canonical_hash(&root["manifest"])
        .map_err(|message| ApiError::new("canonicalization", message))?;
    if root["bundle_sha256"] != identity {
        return Err(ApiError::new(
            "dual-bundle-binding",
            "dual bundle identity mismatch".into(),
        ));
    }
    Ok(identity)
}

/// Compile AILIG-G and execute its typed CIR in one validated transaction.
///
/// The canonical JSON module is materialized once for validation, identity and the
/// returned evidence. Execution reuses the typed module built by the parser.
pub fn compile_and_execute_pure(
    source: &str,
    source_name: &str,
    entrypoint: Option<&str>,
) -> Result<CompileExecutionReceipt, CompileExecutionError> {
    let (typed, compilation) = prepare_compilation(source, source_name)?;
    let document = execute_typed(&typed, &compilation.validation.canonical_sha256, entrypoint)
        .map_err(|message| CompileExecutionError::Api(ApiError::new("pure-execution", message)))?;
    Ok(CompileExecutionReceipt {
        api: API_VERSION,
        module: compilation.module,
        validation: compilation.validation,
        source_map: compilation.source_map,
        execution: ExecutionReceipt {
            api: API_VERSION,
            document,
        },
    })
}
