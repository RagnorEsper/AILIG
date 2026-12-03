//! Terminal process observation bound to one trusted running receipt.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_task_process_outcome(
    receipt: &Value,
    termination: &str,
    exit_code: i64,
    observed_elapsed_ms: u64,
) -> Result<Value, String> {
    validate("task-running-receipt", receipt)?;
    if receipt["schema"] != "ailig.task-running-receipt/0.2" {
        return Err("process outcome requires trusted running receipt".into());
    }
    let (success, cancelled, deadline) = match termination {
        "completed" => (true, false, false),
        "failed" => (false, false, false),
        "cancelled" => (false, true, false),
        "deadline" => (false, false, true),
        _ => return Err("invalid process termination".into()),
    };
    if (termination == "completed") != (exit_code == 0) {
        return Err("process termination and exit code disagree".into());
    }
    let mut outcome = json!({"schema":"ailig.task-process-outcome/0.1","running_receipt_sha256":receipt["receipt_sha256"],"executor_id":receipt["executor_id"],"process_identity_sha256":receipt["process_identity_sha256"],"control_channel_sha256":receipt["control_channel_sha256"],"observed_elapsed_ms":observed_elapsed_ms,"termination":termination,"exit_code":exit_code,"success":success,"cancelled":cancelled,"deadline_exceeded":deadline,"terminal":true,"read_only":true});
    outcome["outcome_sha256"] = Value::String(canonical_hash(&outcome)?);
    validate("task-process-outcome", &outcome)?;
    Ok(outcome)
}
