//! Canonical non-authorizing result for one immutable verification audit request.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn audit_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification(
    request: &Value,
) -> Result<Value, String> {
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request",
        request,
    )?;
    let mut result = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result/0.1","request_sha256":request["request_sha256"],"verification_sha256":request["selection"]["requested_verification_sha256"],"status":"confirmed","authorize":false,"apply":false,"read_only":true});
    result["result_sha256"] = Value::String(canonical_hash(&result)?);
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-result",
        &result,
    )?;
    Ok(result)
}
