//! Verification of an exact receipt selection against a caller-supplied chain.
use crate::{
    build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt, canonical_hash,
    validate,
};
use serde_json::{Value, json};
pub fn verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_selection(
    selection: &Value,
    chain: &Value,
) -> Result<Value, String> {
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt-selection",
        selection,
    )?;
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain",
        chain,
    )?;
    if selection["found"] != true {
        return Err("checkpoint chain receipt selection is absent".into());
    }
    if selection["receipt"]
        != build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(chain)?
    {
        return Err("selected checkpoint chain receipt does not match supplied chain".into());
    }
    let mut verification = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-selection-verification/0.1","selection":selection,"supplied_chain_sha256":chain["chain_sha256"],"receipt_matches":true,"verified":true,"read_only":true});
    verification["verification_sha256"] = Value::String(canonical_hash(&verification)?);
    Ok(verification)
}
