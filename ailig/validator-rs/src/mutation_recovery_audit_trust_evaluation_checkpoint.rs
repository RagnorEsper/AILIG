//! Canonical checkpoint of the complete session-bound trust evaluation journal.
use crate::{MutationRecoveryAuditTrustEvaluationJournal, canonical_hash, validate};
use serde_json::{Value, json};
use std::path::Path;
pub fn checkpoint_mutation_recovery_audit_trust_evaluations(
    root: impl AsRef<Path>,
) -> Result<Value, String> {
    let inventory =
        MutationRecoveryAuditTrustEvaluationJournal::new(root)?.inventory(None, None)?;
    let mut checkpoint = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint/0.1","inventory":inventory,"verified":true,"read_only":true});
    checkpoint["checkpoint_sha256"] = Value::String(canonical_hash(&checkpoint)?);
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint",
        &checkpoint,
    )?;
    Ok(checkpoint)
}
