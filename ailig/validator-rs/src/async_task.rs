//! Immutable proposed asynchronous task bound to a portable resource budget.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_async_task(
    operation: &str,
    arguments: &Value,
    resource_budget: &Value,
    idempotency_key_sha256: &str,
    dependencies: &Value,
) -> Result<Value, String> {
    validate("resource-budget", resource_budget)?;
    let mut task = json!({"schema":"ailig.async-task/0.1","operation":operation,"arguments":arguments,"resource_budget_sha256":resource_budget["budget_sha256"],"idempotency_key_sha256":idempotency_key_sha256,"dependencies":dependencies,"state":"proposed","authorize":false,"apply":false,"read_only":true});
    task["task_sha256"] = Value::String(canonical_hash(&task)?);
    validate("async-task", &task)?;
    Ok(task)
}
