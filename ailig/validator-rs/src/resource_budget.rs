//! Portable, immutable resource budget for future asynchronous tasks.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub fn build_resource_budget(
    max_wall_time_ms: u64,
    max_cpu_time_ms: u64,
    max_memory_bytes: u64,
    max_read_bytes: u64,
    max_write_bytes: u64,
    max_output_bytes: u64,
    max_processes: u64,
) -> Result<Value, String> {
    let mut budget = json!({"schema":"ailig.resource-budget/0.1","max_wall_time_ms":max_wall_time_ms,"max_cpu_time_ms":max_cpu_time_ms,"max_memory_bytes":max_memory_bytes,"max_read_bytes":max_read_bytes,"max_write_bytes":max_write_bytes,"max_output_bytes":max_output_bytes,"max_processes":max_processes,"enforcement":"hard","authorize":false,"read_only":true});
    budget["budget_sha256"] = Value::String(canonical_hash(&budget)?);
    validate("resource-budget", &budget)?;
    Ok(budget)
}
