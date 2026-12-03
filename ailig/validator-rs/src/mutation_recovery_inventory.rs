//! Canonical read-only inventory of every discoverable mutation recovery plan.
use crate::{canonical_hash, inspect_mutation_recovery, validate};
use serde_json::{Value, json};
use std::{collections::BTreeSet, fs, path::Path};
fn is_hash(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || matches!(b, b'a'..=b'f'))
}
pub fn inspect_mutation_recovery_inventory(root: impl AsRef<Path>) -> Result<Value, String> {
    let base = root.as_ref();
    let mut plans = BTreeSet::new();
    let mut invalid = 0_u64;
    let states = base.join("mutation-states");
    let transcripts = base.join("mutation-transcripts");
    let receipts = base.join("mutation-transcript-receipts");
    if states.exists() {
        for entry in fs::read_dir(states).map_err(|e| e.to_string())? {
            let path = entry.map_err(|e| e.to_string())?.path();
            let name = path.file_name().and_then(|n| n.to_str()).unwrap_or("");
            if path.is_dir() && is_hash(name) {
                plans.insert(name.to_owned());
            } else {
                invalid += 1
            }
        }
    }
    if transcripts.exists() {
        for entry in fs::read_dir(transcripts).map_err(|e| e.to_string())? {
            let path = entry.map_err(|e| e.to_string())?.path();
            let name = path.file_name().and_then(|n| n.to_str()).unwrap_or("");
            let stem = path.file_stem().and_then(|n| n.to_str()).unwrap_or("");
            if path.is_file() && path.extension().is_some_and(|e| e == "json") && is_hash(stem) {
                plans.insert(stem.to_owned());
            } else if !name.starts_with(".pending-") {
                invalid += 1
            }
        }
    }
    if receipts.exists() {
        for entry in fs::read_dir(receipts).map_err(|e| e.to_string())? {
            let path = entry.map_err(|e| e.to_string())?.path();
            let name = path.file_name().and_then(|n| n.to_str()).unwrap_or("");
            if name.starts_with(".pending-") {
                continue;
            }
            let item = fs::read(&path)
                .ok()
                .and_then(|bytes| serde_json::from_slice::<Value>(&bytes).ok())
                .filter(|value| validate("mutation-transcript-receipt", value).is_ok());
            let Some(item) = item else {
                invalid += 1;
                continue;
            };
            if !path.is_file()
                || path.extension().is_none_or(|e| e != "json")
                || path.file_stem().and_then(|n| n.to_str()) != item["receipt_sha256"].as_str()
            {
                invalid += 1;
                continue;
            }
            plans.insert(item["plan_sha256"].as_str().expect("hash").to_owned());
        }
    }
    let entries = plans
        .iter()
        .map(|plan| inspect_mutation_recovery(base, plan))
        .collect::<Result<Vec<_>, _>>()?;
    let count = |status: &str| {
        entries
            .iter()
            .filter(|entry| entry["status"] == status)
            .count()
    };
    let mut inventory = json!({"schema":"ailig.mutation-recovery-inventory/0.1","entries":entries,"counts":{"complete":count("complete"),"incomplete":count("incomplete"),"corrupt":count("corrupt")},"invalid_entries":invalid,"read_only":true});
    inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
    validate("mutation-recovery-inventory", &inventory)?;
    Ok(inventory)
}
