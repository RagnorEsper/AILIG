//! Assemble externally signed backend start evidence.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_task_backend_start_attestation(
    evidence: &Value,
    public_key: &str,
    signature: &str,
) -> Result<Value, String> {
    validate("task-backend-start-evidence", evidence)?;
    let mut value = json!({"schema":"ailig.task-backend-start-attestation/0.1","evidence":evidence,"algorithm":"ed25519","public_key":public_key,"signature":signature,"read_only":true});
    value["attestation_sha256"] = Value::String(canonical_hash(&value)?);
    validate("task-backend-start-attestation", &value)?;
    Ok(value)
}
