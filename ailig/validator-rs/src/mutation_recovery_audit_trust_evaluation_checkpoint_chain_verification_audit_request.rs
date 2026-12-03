//! Immutable, non-authorizing request to audit one exactly selected verification.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};

pub fn build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_verification_audit_request(
    selection: &Value,
) -> Result<Value, String> {
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification-selection",
        selection,
    )?;
    if selection["found"] != true {
        return Err("checkpoint chain verification selection is absent".into());
    }
    let mut request = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request/0.1","selection":selection,"purpose":"integrity-review","authorize":false,"apply":false,"read_only":true});
    request["request_sha256"] = Value::String(canonical_hash(&request)?);
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-verification-audit-request",
        &request,
    )?;
    Ok(request)
}
