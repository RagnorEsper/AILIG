//! Pure admission decision that never enqueues or executes a task.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn decide_task_admission(
    task: &Value,
    budget: &Value,
    capacity: &Value,
) -> Result<Value, String> {
    validate("async-task", task)?;
    validate("resource-budget", budget)?;
    validate("executor-capacity", capacity)?;
    if task["resource_budget_sha256"] != budget["budget_sha256"] {
        return Err("asynchronous task resource budget binding mismatch".into());
    }
    let dimensions = [
        "max_wall_time_ms",
        "max_cpu_time_ms",
        "max_memory_bytes",
        "max_read_bytes",
        "max_write_bytes",
        "max_output_bytes",
        "max_processes",
    ];
    let (decision, reason) = if capacity["supports_hard_budget"] != true {
        ("rejected-budget", "hard-budget-unsupported")
    } else if dimensions
        .iter()
        .any(|key| budget[*key].as_u64().unwrap() > capacity[*key].as_u64().unwrap())
    {
        ("rejected-budget", "budget-exceeds-capacity")
    } else if capacity["queue_depth"].as_u64().unwrap()
        >= capacity["queue_capacity"].as_u64().unwrap()
            - capacity["recovery_reserved"].as_u64().unwrap()
    {
        ("deferred", "general-queue-capacity-reserved")
    } else {
        ("accepted", "capacity-available")
    };
    let mut admission = json!({"schema":"ailig.task-admission/0.1","task_sha256":task["task_sha256"],"resource_budget_sha256":budget["budget_sha256"],"capacity_sha256":capacity["capacity_sha256"],"decision":decision,"reason":reason,"enqueue":false,"authorize":false,"apply":false,"read_only":true});
    admission["admission_sha256"] = Value::String(canonical_hash(&admission)?);
    validate("task-admission", &admission)?;
    Ok(admission)
}

pub fn decide_scheduled_task_admission(
    task: &Value,
    budget: &Value,
    capacity: &Value,
    schedule: &Value,
    observed_elapsed_ms: u64,
) -> Result<Value, String> {
    validate("async-task", task)?;
    validate("resource-budget", budget)?;
    validate("executor-capacity", capacity)?;
    validate("task-schedule", schedule)?;
    if task["resource_budget_sha256"] != budget["budget_sha256"] {
        return Err("asynchronous task resource budget binding mismatch".into());
    }
    if capacity["observed_epoch_sha256"] != schedule["observed_epoch_sha256"] {
        return Err("task schedule and executor capacity epoch mismatch".into());
    }
    if observed_elapsed_ms > 604_800_000 {
        return Err("observed elapsed time out of range".into());
    }
    let dimensions = [
        "max_wall_time_ms",
        "max_cpu_time_ms",
        "max_memory_bytes",
        "max_read_bytes",
        "max_write_bytes",
        "max_output_bytes",
        "max_processes",
    ];
    let (decision, reason) = if observed_elapsed_ms >= schedule["deadline_ms"].as_u64().unwrap() {
        ("rejected-schedule", "schedule-expired")
    } else if observed_elapsed_ms < schedule["eligible_after_ms"].as_u64().unwrap() {
        ("deferred", "not-yet-eligible")
    } else if capacity["supports_hard_budget"] != true {
        ("rejected-budget", "hard-budget-unsupported")
    } else if dimensions
        .iter()
        .any(|key| budget[*key].as_u64().unwrap() > capacity[*key].as_u64().unwrap())
    {
        ("rejected-budget", "budget-exceeds-capacity")
    } else if capacity["queue_depth"].as_u64().unwrap()
        >= capacity["queue_capacity"].as_u64().unwrap()
            - capacity["recovery_reserved"].as_u64().unwrap()
    {
        ("deferred", "general-queue-capacity-reserved")
    } else {
        ("accepted", "capacity-and-schedule-available")
    };
    let mut admission = json!({"schema":"ailig.task-admission/0.2","task_sha256":task["task_sha256"],"resource_budget_sha256":budget["budget_sha256"],"capacity_sha256":capacity["capacity_sha256"],"schedule_sha256":schedule["schedule_sha256"],"observed_elapsed_ms":observed_elapsed_ms,"decision":decision,"reason":reason,"enqueue":false,"authorize":false,"apply":false,"read_only":true});
    admission["admission_sha256"] = Value::String(canonical_hash(&admission)?);
    validate("task-admission", &admission)?;
    Ok(admission)
}
