//! Read-only local trust policy for externally signed recovery audit attestations.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_mutation_recovery_audit_trust_policy(
    policy: &str,
    keys: &[String],
) -> Result<Value, String> {
    let mut trusted = keys.to_vec();
    trusted.sort();
    trusted.dedup();
    let mut value = json!({"schema":"ailig.mutation-recovery-audit-trust-policy/0.1","policy":policy,"trusted_public_keys":trusted,"read_only":true});
    value["policy_sha256"] = Value::String(canonical_hash(&value)?);
    validate("mutation-recovery-audit-trust-policy", &value)?;
    Ok(value)
}
pub fn evaluate_mutation_recovery_audit_trust(
    policy: &Value,
    attestation: &Value,
) -> Result<Value, String> {
    validate("mutation-recovery-audit-trust-policy", policy)?;
    validate("mutation-recovery-simulation-attestation", attestation)?;
    let trusted = policy["trusted_public_keys"]
        .as_array()
        .unwrap()
        .contains(&attestation["public_key"]);
    let mut evaluation = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation/0.1","policy":policy,"attestation":attestation,"status":if trusted{"trusted"}else{"untrusted"},"reason":if trusted{"key_allowlisted"}else{"key_not_allowlisted"},"read_only":true});
    evaluation["evaluation_sha256"] = Value::String(canonical_hash(&evaluation)?);
    validate("mutation-recovery-audit-trust-evaluation", &evaluation)?;
    Ok(evaluation)
}
