//! Canonical read-only inventory of queued entries and their exact schedules.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};
pub fn build_task_queue_inventory(entries: &[Value], schedules: &[Value]) -> Result<Value, String> {
    let mut by_hash = BTreeMap::new();
    for schedule in schedules {
        validate("task-schedule", schedule)?;
        let identity = schedule["schedule_sha256"].as_str().unwrap().to_owned();
        if by_hash.insert(identity, schedule.clone()).is_some() {
            return Err("duplicate task schedule identity".into());
        }
    }
    let mut identities = BTreeSet::new();
    let mut paired = vec![];
    for entry in entries {
        validate("task-queue-entry", entry)?;
        let schedule = by_hash
            .get(entry["schedule_sha256"].as_str().unwrap())
            .ok_or("task queue entry schedule is unavailable")?;
        if entry["observed_epoch_sha256"] != schedule["observed_epoch_sha256"] {
            return Err("task queue entry schedule epoch mismatch".into());
        }
        if !identities.insert(entry["entry_sha256"].as_str().unwrap().to_owned()) {
            return Err("duplicate task queue entry identity".into());
        }
        paired.push(json!({"entry":entry,"schedule":schedule}))
    }
    paired.sort_by(|left, right| {
        left["entry"]["entry_sha256"]
            .as_str()
            .cmp(&right["entry"]["entry_sha256"].as_str())
    });
    let mut counts = BTreeMap::from([("cognitive", 0_u64), ("infrastructure", 0), ("recovery", 0)]);
    for pair in &paired {
        *counts
            .get_mut(pair["schedule"]["criticality"].as_str().unwrap())
            .unwrap() += 1
    }
    let mut inventory = json!({"schema":"ailig.task-queue-inventory/0.1","entries":paired,"total":entries.len(),"criticality_counts":counts,"read_only":true});
    inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
    validate("task-queue-inventory", &inventory)?;
    Ok(inventory)
}
