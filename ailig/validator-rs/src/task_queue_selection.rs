//! Deterministic recovery-first queue selection with bounded priority bursts.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
fn oldest<'a>(values: impl Iterator<Item = &'a Value>) -> Option<&'a Value> {
    values.min_by_key(|pair| {
        (
            pair["entry"]["queued_elapsed_ms"].as_u64().unwrap(),
            pair["entry"]["entry_sha256"].as_str().unwrap(),
        )
    })
}
pub fn select_task_queue_entry(
    inventory: &Value,
    observed_epoch_sha256: &str,
    observed_elapsed_ms: u64,
    max_priority_burst: u64,
    consecutive_priority_picks: u64,
) -> Result<Value, String> {
    validate("task-queue-inventory", inventory)?;
    if observed_epoch_sha256.len() != 64
        || !observed_epoch_sha256
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
    {
        return Err("invalid observed epoch identity".into());
    }
    if observed_elapsed_ms > 604_800_000 {
        return Err("observed elapsed time out of range".into());
    }
    if !(1..=1024).contains(&max_priority_burst) {
        return Err("priority burst limit out of range".into());
    }
    if consecutive_priority_picks > max_priority_burst {
        return Err("consecutive priority picks out of range".into());
    }
    let eligible: Vec<&Value> = inventory["entries"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|pair| {
            pair["entry"]["observed_epoch_sha256"] == observed_epoch_sha256
                && pair["schedule"]["eligible_after_ms"].as_u64().unwrap() <= observed_elapsed_ms
                && observed_elapsed_ms < pair["schedule"]["deadline_ms"].as_u64().unwrap()
        })
        .collect();
    let recovery = oldest(
        eligible
            .iter()
            .copied()
            .filter(|pair| pair["schedule"]["criticality"] == "recovery"),
    );
    let (selected, reason, next) = if let Some(value) = recovery {
        (Some(value), "recovery-first", 0)
    } else if eligible.is_empty() {
        (None, "no-eligible-task", 0)
    } else {
        let background: Vec<&Value> = eligible
            .iter()
            .copied()
            .filter(|pair| pair["schedule"]["priority_class"] == "background")
            .collect();
        if consecutive_priority_picks >= max_priority_burst && !background.is_empty() {
            let value = background
                .into_iter()
                .min_by_key(|pair| {
                    (
                        if pair["schedule"]["criticality"] == "infrastructure" {
                            0
                        } else {
                            1
                        },
                        pair["entry"]["queued_elapsed_ms"].as_u64().unwrap(),
                        pair["entry"]["entry_sha256"].as_str().unwrap(),
                    )
                })
                .unwrap();
            (Some(value), "priority-burst-relief", 0)
        } else {
            let value = eligible
                .into_iter()
                .min_by_key(|pair| {
                    let priority = match pair["schedule"]["priority_class"].as_str().unwrap() {
                        "urgent" => 0,
                        "normal" => 1,
                        _ => 2,
                    };
                    let criticality = if pair["schedule"]["criticality"] == "infrastructure" {
                        0
                    } else {
                        1
                    };
                    (
                        priority,
                        criticality,
                        pair["entry"]["queued_elapsed_ms"].as_u64().unwrap(),
                        pair["entry"]["entry_sha256"].as_str().unwrap(),
                    )
                })
                .unwrap();
            let next = if value["schedule"]["priority_class"] == "urgent" {
                consecutive_priority_picks + 1
            } else {
                0
            };
            (Some(value), "priority-order", next)
        }
    };
    let selected_identity = selected
        .map(|value| value["entry"]["entry_sha256"].clone())
        .unwrap_or(Value::Null);
    let mut selection = json!({"schema":"ailig.task-queue-selection/0.1","inventory_sha256":inventory["inventory_sha256"],"observed_epoch_sha256":observed_epoch_sha256,"observed_elapsed_ms":observed_elapsed_ms,"max_priority_burst":max_priority_burst,"consecutive_priority_picks":consecutive_priority_picks,"found":selected.is_some(),"selected_entry_sha256":selected_identity,"reason":reason,"next_consecutive_priority_picks":next,"dequeue":false,"authorize":false,"read_only":true});
    selection["selection_sha256"] = Value::String(canonical_hash(&selection)?);
    validate("task-queue-selection", &selection)?;
    Ok(selection)
}
