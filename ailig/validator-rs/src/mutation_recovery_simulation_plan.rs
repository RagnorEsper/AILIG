//! Derive a non-applying recovery plan only from a validated bound decision.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};

pub fn plan_mutation_recovery_simulation(decision: &Value) -> Result<Value, String> {
    validate("mutation-recovery-decision", decision)?;
    let (status, reason, invalid, targets) = if decision["status"] == "ready" {
        let targets=decision["inventory"]["entries"].as_array().unwrap().iter().filter(|entry|entry["status"]!="complete").map(|entry|json!({"plan_sha256":entry["plan_sha256"],"report_sha256":entry["report_sha256"],"observed_status":entry["status"],"recommendation":if entry["status"]=="incomplete"{"inspect_missing_artifacts"}else{"quarantine_candidate"}})).collect::<Vec<_>>();
        (
            "planned",
            "stable_inventory",
            decision["inventory"]["invalid_entries"].clone(),
            targets,
        )
    } else {
        (
            "blocked",
            decision["reason"].as_str().unwrap(),
            json!(0),
            vec![],
        )
    };
    let mut plan = json!({"schema":"ailig.mutation-recovery-simulation-plan/0.1","decision":decision,"status":status,"reason":reason,"targets":targets,"invalid_entries":invalid,"apply":false,"changed":false});
    plan["plan_sha256"] = Value::String(canonical_hash(&plan)?);
    validate("mutation-recovery-simulation-plan", &plan)?;
    Ok(plan)
}
pub fn persist_mutation_recovery_simulation_plan(
    root: impl AsRef<std::path::Path>,
    decision: &Value,
) -> Result<Value, String> {
    let plan = plan_mutation_recovery_simulation(decision)?;
    crate::MutationRecoverySimulationPlanJournal::new(root)?.record(&plan)?;
    Ok(plan)
}
