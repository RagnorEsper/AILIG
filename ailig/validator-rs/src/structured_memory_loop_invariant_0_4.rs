//! Persistent temporal-memory invariant for one bounded loop iteration 0.4.
use crate::structured_memory_join_0_4::analyze_structured_memory_joins_0_4;
use crate::{Result, canonical_hash, validate_structured_memory_schedule_0_4};
use serde_json::{Value, json};
use std::collections::BTreeSet;
pub fn validate_structured_memory_loop_invariant_plan_0_4(value: &Value) -> Result<()> {
    let root = value
        .as_object()
        .ok_or("$: memory loop invariant plan members differ")?;
    if root.keys().map(String::as_str).collect::<BTreeSet<_>>()
        != BTreeSet::from([
            "initial_state",
            "plan_sha256",
            "read_only",
            "schedule",
            "schema",
        ])
    {
        return Err("$: memory loop invariant plan members differ".into());
    }
    if value["schema"] != "ailig.structured-memory-loop-invariant-plan/0.4"
        || value["read_only"] != true
    {
        return Err("$.schema: unsupported memory loop invariant plan".into());
    }
    validate_structured_memory_schedule_0_4(&value["schedule"])?;
    analyze_structured_memory_joins_0_4(&value["schedule"], Some(&value["initial_state"]), false)?;
    let mut unsigned = value.clone();
    unsigned.as_object_mut().unwrap().remove("plan_sha256");
    if value["plan_sha256"] != canonical_hash(&unsigned)? {
        return Err("$.plan_sha256: memory loop invariant plan identity mismatch".into());
    }
    Ok(())
}
pub fn prove_structured_memory_loop_invariant_0_4(value: &Value) -> Result<Value> {
    validate_structured_memory_loop_invariant_plan_0_4(value)?;
    let analysis = analyze_structured_memory_joins_0_4(
        &value["schedule"],
        Some(&value["initial_state"]),
        false,
    )?;
    if analysis["exit_states"]
        .as_array()
        .unwrap()
        .iter()
        .any(|state| state != &value["initial_state"])
    {
        return Err("$.schedule: loop iteration does not preserve temporal invariant".into());
    }
    let mut proof = json!({"schema":"ailig.structured-memory-loop-invariant-proof/0.4","plan_sha256":value["plan_sha256"],"schedule_sha256":value["schedule"]["schedule_sha256"],"initial_state":value["initial_state"],"joins":analysis["joins"],"calls":analysis["calls"],"exit_states":analysis["exit_states"],"read_only":true});
    proof["proof_sha256"] = json!(canonical_hash(&proof)?);
    Ok(proof)
}
