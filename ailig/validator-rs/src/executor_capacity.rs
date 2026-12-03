//! Immutable executor capacity snapshot for pure task admission.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
#[allow(clippy::too_many_arguments)]
pub fn build_executor_capacity(
    executor_id: &str,
    observed_epoch_sha256: &str,
    max_wall_time_ms: u64,
    max_cpu_time_ms: u64,
    max_memory_bytes: u64,
    max_read_bytes: u64,
    max_write_bytes: u64,
    max_output_bytes: u64,
    max_processes: u64,
    queue_capacity: u64,
    queue_depth: u64,
    recovery_reserved: u64,
    supports_hard_budget: bool,
) -> Result<Value, String> {
    let mut capacity = json!({"schema":"ailig.executor-capacity/0.1","executor_id":executor_id,"observed_epoch_sha256":observed_epoch_sha256,"max_wall_time_ms":max_wall_time_ms,"max_cpu_time_ms":max_cpu_time_ms,"max_memory_bytes":max_memory_bytes,"max_read_bytes":max_read_bytes,"max_write_bytes":max_write_bytes,"max_output_bytes":max_output_bytes,"max_processes":max_processes,"queue_capacity":queue_capacity,"queue_depth":queue_depth,"recovery_reserved":recovery_reserved,"supports_hard_budget":supports_hard_budget,"read_only":true});
    capacity["capacity_sha256"] = Value::String(canonical_hash(&capacity)?);
    validate("executor-capacity", &capacity)?;
    Ok(capacity)
}
