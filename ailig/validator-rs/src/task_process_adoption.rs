//! Authorized but non-adopting request to recover one live process control handle.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_task_process_adoption_request(
    reconciliation: &Value,
    receipt: &Value,
    consumption: &Value,
) -> Result<Value, String> {
    validate("task-process-reconciliation", reconciliation)?;
    validate("task-running-receipt", receipt)?;
    validate("ticket-consumption", consumption)?;
    if receipt["schema"] != "ailig.task-running-receipt/0.2" {
        return Err("process adoption requires trusted running receipt".into());
    }
    let matches = reconciliation["entries"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|entry| entry["running_receipt_sha256"] == receipt["receipt_sha256"])
        .collect::<Vec<_>>();
    if matches.len() != 1
        || matches[0]["state"] != "running"
        || matches[0]["action"] != "live-unmanaged"
        || matches[0]["process_identity_sha256"] != receipt["process_identity_sha256"]
    {
        return Err("process adoption requires exact live unmanaged entry".into());
    }
    if consumption["namespace"] != receipt["executor_id"]
        || consumption["capability"] != "task.process.adopt"
    {
        return Err("process adoption authorization scope mismatch".into());
    }
    let entry = matches[0];
    let mut request = json!({"schema":"ailig.task-process-adoption-request/0.1","reconciliation_sha256":reconciliation["reconciliation_sha256"],"request_sha256":entry["request_sha256"],"running_receipt_sha256":receipt["receipt_sha256"],"process_identity_sha256":receipt["process_identity_sha256"],"consumption_sha256":consumption["consumption_sha256"],"principal":consumption["principal"],"executor_id":receipt["executor_id"],"state":"adoption-requested","authorized":true,"adopted":false,"mutated":false,"read_only":true});
    request["adoption_request_sha256"] = Value::String(canonical_hash(&request)?);
    validate("task-process-adoption-request", &request)?;
    Ok(request)
}
