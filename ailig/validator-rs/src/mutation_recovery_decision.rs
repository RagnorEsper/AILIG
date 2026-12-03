//! Build a read-only recovery decision from an explicitly bound scan selection.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};

pub fn decide_mutation_recovery(selection: &Value) -> Result<Value, String> {
    validate("mutation-recovery-scan-selection", selection)?;
    let records = selection["records"].as_array().unwrap();
    let mut identities = records
        .iter()
        .map(|record| record["record_sha256"].clone())
        .collect::<Vec<_>>();
    identities.sort_by_key(|identity| identity.as_str().unwrap().to_owned());
    let (status, reason, inventory) = if records.is_empty() {
        ("blocked", "no_matching_record", Value::Null)
    } else if records
        .iter()
        .any(|record| record["session"]["result"] != "stable")
    {
        ("blocked", "unstable_scan", Value::Null)
    } else {
        let first = &records[0]["session"]["inventory"];
        if records.iter().any(|record| {
            record["session"]["inventory"]["inventory_sha256"] != first["inventory_sha256"]
        }) {
            ("blocked", "conflicting_inventory", Value::Null)
        } else {
            ("ready", "stable_inventory", first.clone())
        }
    };
    let mut decision = json!({"schema":"ailig.mutation-recovery-decision/0.1","selection_sha256":selection["selection_sha256"],"status":status,"reason":reason,"record_sha256s":identities,"inventory":inventory,"read_only":true});
    decision["decision_sha256"] = Value::String(canonical_hash(&decision)?);
    validate("mutation-recovery-decision", &decision)?;
    Ok(decision)
}
