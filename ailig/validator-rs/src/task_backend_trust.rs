//! Explicit backend-key policy and pure attestation trust evaluation.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_task_backend_trust_policy(
    policy_id: &str,
    executor_id: &str,
    keys: &[Value],
) -> Result<Value, String> {
    let mut policy = json!({"schema":"ailig.task-backend-trust-policy/0.1","policy_id":policy_id,"executor_id":executor_id,"trusted_public_keys":keys,"read_only":true});
    policy["policy_sha256"] = Value::String(canonical_hash(&policy)?);
    validate("task-backend-trust-policy", &policy)?;
    Ok(policy)
}
pub fn evaluate_task_backend_attestation(
    policy: &Value,
    attestation: &Value,
) -> Result<Value, String> {
    validate("task-backend-trust-policy", policy)?;
    validate("task-backend-start-attestation", attestation)?;
    let executor_matches = attestation["evidence"]["executor_id"] == policy["executor_id"];
    let key_trusted = policy["trusted_public_keys"]
        .as_array()
        .unwrap()
        .contains(&attestation["public_key"]);
    let trusted = executor_matches && key_trusted;
    let reason = if trusted {
        "trusted-key"
    } else if !executor_matches {
        "executor-mismatch"
    } else {
        "untrusted-key"
    };
    let mut evaluation = json!({"schema":"ailig.task-backend-trust-evaluation/0.1","policy_sha256":policy["policy_sha256"],"attestation_sha256":attestation["attestation_sha256"],"executor_id":attestation["evidence"]["executor_id"],"public_key":attestation["public_key"],"status":if trusted{"trusted"}else{"untrusted"},"reason":reason,"read_only":true});
    evaluation["evaluation_sha256"] = Value::String(canonical_hash(&evaluation)?);
    validate("task-backend-trust-evaluation", &evaluation)?;
    Ok(evaluation)
}
