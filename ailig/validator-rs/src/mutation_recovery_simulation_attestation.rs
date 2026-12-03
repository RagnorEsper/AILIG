//! Assemble an externally signed, optional audit attestation.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_mutation_recovery_simulation_attestation(
    audit: &Value,
    public_key: &str,
    signature: &str,
) -> Result<Value, String> {
    validate("mutation-recovery-simulation-audit", audit)?;
    let mut attestation = json!({"schema":"ailig.mutation-recovery-simulation-attestation/0.1","audit":audit,"algorithm":"ed25519","public_key":public_key,"signature":signature,"read_only":true});
    attestation["attestation_sha256"] = Value::String(canonical_hash(&attestation)?);
    validate("mutation-recovery-simulation-attestation", &attestation)?;
    Ok(attestation)
}
