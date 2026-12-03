//! Canonical active/expired/stale classification over a complete claim chain.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};
pub fn build_task_queue_claim_inventory(
    claims: &[Value],
    observed_epoch_sha256: &str,
    observed_elapsed_ms: u64,
) -> Result<Value, String> {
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
    let mut previous = Value::Null;
    let mut seen = BTreeSet::new();
    let mut entries = vec![];
    let mut counts = BTreeMap::from([("active", 0_u64), ("expired", 0), ("stale-epoch", 0)]);
    for (index, claim) in claims.iter().enumerate() {
        validate("task-queue-claim", claim)?;
        if claim["sequence"].as_u64() != Some(index as u64)
            || claim["previous_claim_sha256"] != previous
            || !seen.insert(claim["queue_entry_sha256"].as_str().unwrap().to_owned())
        {
            return Err("task queue claim chain is invalid".into());
        }
        previous = claim["claim_sha256"].clone();
        let status = if claim["observed_epoch_sha256"] != observed_epoch_sha256 {
            "stale-epoch"
        } else if observed_elapsed_ms < claim["lease_deadline_ms"].as_u64().unwrap() {
            "active"
        } else {
            "expired"
        };
        *counts.get_mut(status).unwrap() += 1;
        entries.push(json!({"claim":claim,"status":status}))
    }
    let mut inventory = json!({"schema":"ailig.task-queue-claim-inventory/0.1","observed_epoch_sha256":observed_epoch_sha256,"observed_elapsed_ms":observed_elapsed_ms,"entries":entries,"total":claims.len(),"status_counts":counts,"read_only":true});
    inventory["inventory_sha256"] = Value::String(canonical_hash(&inventory)?);
    validate("task-queue-claim-inventory", &inventory)?;
    Ok(inventory)
}
