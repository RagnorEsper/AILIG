//! Backend start evidence and composed running receipt.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_task_backend_start_evidence(
    request: &Value,
    claim: &Value,
    backend: &str,
    process: &str,
    channel: &str,
    observation: &str,
    started: u64,
) -> Result<Value, String> {
    validate("task-start-request", request)?;
    validate("task-queue-claim", claim)?;
    if request["claim_sha256"] != claim["claim_sha256"]
        || request["executor_id"] != claim["executor_id"]
    {
        return Err("backend start evidence request binding mismatch".into());
    }
    if started < claim["claimed_elapsed_ms"].as_u64().unwrap()
        || started >= claim["lease_deadline_ms"].as_u64().unwrap()
    {
        return Err("backend start observation outside claim lease".into());
    }
    let mut evidence = json!({"schema":"ailig.task-backend-start-evidence/0.1","request_sha256":request["request_sha256"],"claim_sha256":claim["claim_sha256"],"executor_id":claim["executor_id"],"observed_epoch_sha256":claim["observed_epoch_sha256"],"started_elapsed_ms":started,"backend_instance_sha256":backend,"process_identity_sha256":process,"control_channel_sha256":channel,"observation_sha256":observation,"observed_running":true,"exit_observed":false,"read_only":true});
    evidence["evidence_sha256"] = Value::String(canonical_hash(&evidence)?);
    validate("task-backend-start-evidence", &evidence)?;
    Ok(evidence)
}
pub fn build_trusted_task_running_receipt(
    request: &Value,
    claim: &Value,
    attestation: &Value,
    evaluation: &Value,
) -> Result<Value, String> {
    validate("task-start-request", request)?;
    validate("task-queue-claim", claim)?;
    validate("task-backend-start-attestation", attestation)?;
    validate("task-backend-trust-evaluation", evaluation)?;
    let evidence = &attestation["evidence"];
    if evaluation["status"] != "trusted"
        || evaluation["attestation_sha256"] != attestation["attestation_sha256"]
        || evaluation["public_key"] != attestation["public_key"]
        || evaluation["executor_id"] != evidence["executor_id"]
    {
        return Err("trusted running receipt requires matching trusted evaluation".into());
    }
    if evidence["request_sha256"] != request["request_sha256"]
        || evidence["claim_sha256"] != claim["claim_sha256"]
        || evidence["executor_id"] != claim["executor_id"]
        || evidence["observed_epoch_sha256"] != claim["observed_epoch_sha256"]
    {
        return Err("trusted running evidence binding mismatch".into());
    }
    let started = evidence["started_elapsed_ms"].as_u64().unwrap();
    if started < claim["claimed_elapsed_ms"].as_u64().unwrap()
        || started >= claim["lease_deadline_ms"].as_u64().unwrap()
    {
        return Err("trusted running evidence outside claim lease".into());
    }
    let mut receipt = json!({"schema":"ailig.task-running-receipt/0.2","request_sha256":request["request_sha256"],"claim_sha256":claim["claim_sha256"],"evidence_sha256":evidence["evidence_sha256"],"attestation_sha256":attestation["attestation_sha256"],"trust_evaluation_sha256":evaluation["evaluation_sha256"],"executor_id":claim["executor_id"],"process_identity_sha256":evidence["process_identity_sha256"],"control_channel_sha256":evidence["control_channel_sha256"],"state":"running","start":true,"trusted":true,"apply":false,"read_only":true});
    receipt["receipt_sha256"] = Value::String(canonical_hash(&receipt)?);
    validate("task-running-receipt", &receipt)?;
    Ok(receipt)
}
pub fn build_task_running_receipt(
    request: &Value,
    claim: &Value,
    evidence: &Value,
) -> Result<Value, String> {
    validate("task-start-request", request)?;
    validate("task-queue-claim", claim)?;
    validate("task-backend-start-evidence", evidence)?;
    if evidence["request_sha256"] != request["request_sha256"]
        || evidence["claim_sha256"] != claim["claim_sha256"]
        || evidence["executor_id"] != claim["executor_id"]
        || evidence["observed_epoch_sha256"] != claim["observed_epoch_sha256"]
    {
        return Err("task running evidence binding mismatch".into());
    }
    let started = evidence["started_elapsed_ms"].as_u64().unwrap();
    if started < claim["claimed_elapsed_ms"].as_u64().unwrap()
        || started >= claim["lease_deadline_ms"].as_u64().unwrap()
    {
        return Err("task running evidence outside claim lease".into());
    }
    let mut receipt = json!({"schema":"ailig.task-running-receipt/0.1","request_sha256":request["request_sha256"],"claim_sha256":claim["claim_sha256"],"evidence_sha256":evidence["evidence_sha256"],"executor_id":claim["executor_id"],"process_identity_sha256":evidence["process_identity_sha256"],"control_channel_sha256":evidence["control_channel_sha256"],"state":"running","start":true,"apply":false,"read_only":true});
    receipt["receipt_sha256"] = Value::String(canonical_hash(&receipt)?);
    validate("task-running-receipt", &receipt)?;
    Ok(receipt)
}
