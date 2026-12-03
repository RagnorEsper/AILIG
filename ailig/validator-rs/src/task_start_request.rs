//! Authorized but non-executing dispatch request for one active claim.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_task_start_request(
    claim: &Value,
    inventory: &Value,
    consumption: &Value,
) -> Result<Value, String> {
    validate("task-queue-claim", claim)?;
    validate("task-queue-claim-inventory", inventory)?;
    validate("ticket-consumption", consumption)?;
    let matches: Vec<&Value> = inventory["entries"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|entry| entry["claim"]["claim_sha256"] == claim["claim_sha256"])
        .collect();
    if matches.len() != 1 || matches[0]["status"] != "active" {
        return Err("task start requires exactly one active claim".into());
    }
    if consumption["namespace"] != claim["executor_id"] || consumption["capability"] != "task.start"
    {
        return Err("task start authorization scope mismatch".into());
    }
    let mut request = json!({"schema":"ailig.task-start-request/0.1","claim_sha256":claim["claim_sha256"],"claim_inventory_sha256":inventory["inventory_sha256"],"consumption_sha256":consumption["consumption_sha256"],"principal":consumption["principal"],"executor_id":claim["executor_id"],"backend_operation":"process.start","state":"dispatch-requested","authorized":true,"start":false,"apply":false,"read_only":true});
    request["request_sha256"] = Value::String(canonical_hash(&request)?);
    validate("task-start-request", &request)?;
    Ok(request)
}
