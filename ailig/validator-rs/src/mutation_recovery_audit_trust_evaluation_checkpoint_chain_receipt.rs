//! Compact receipt for an explicitly derived checkpoint chain.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(
    chain: &Value,
) -> Result<Value, String> {
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain",
        chain,
    )?;
    let mut receipt = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt/0.1","chain_sha256":chain["chain_sha256"],"genesis_checkpoint_sha256":chain["genesis_checkpoint_sha256"],"target_checkpoint_sha256":chain["target_checkpoint_sha256"],"terminal_checkpoint_sha256":chain["checkpoint_path"].as_array().unwrap().last().unwrap(),"checkpoint_path_sha256":canonical_hash(&chain["checkpoint_path"])? ,"length":chain["length"],"verified":true,"read_only":true});
    receipt["receipt_sha256"] = Value::String(canonical_hash(&receipt)?);
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt",
        &receipt,
    )?;
    Ok(receipt)
}
pub fn verify_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(
    receipt: &Value,
    chain: &Value,
) -> Result<(), String> {
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain-receipt",
        receipt,
    )?;
    if *receipt != build_mutation_recovery_audit_trust_evaluation_checkpoint_chain_receipt(chain)? {
        return Err("checkpoint chain receipt does not match chain".into());
    }
    Ok(())
}
