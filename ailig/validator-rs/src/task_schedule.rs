//! Portable scheduling intent relative to an explicit monotonic epoch.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_task_schedule(
    observed_epoch_sha256: &str,
    eligible_after_ms: u64,
    deadline_ms: u64,
    priority_class: &str,
    criticality: &str,
    cancellation_policy: &str,
    cancellation_grace_ms: u64,
) -> Result<Value, String> {
    let mut schedule = json!({"schema":"ailig.task-schedule/0.1","observed_epoch_sha256":observed_epoch_sha256,"eligible_after_ms":eligible_after_ms,"deadline_ms":deadline_ms,"priority_class":priority_class,"criticality":criticality,"cancellation_policy":cancellation_policy,"cancellation_grace_ms":cancellation_grace_ms,"authorize":false,"enqueue":false,"read_only":true});
    schedule["schedule_sha256"] = Value::String(canonical_hash(&schedule)?);
    validate("task-schedule", &schedule)?;
    Ok(schedule)
}
