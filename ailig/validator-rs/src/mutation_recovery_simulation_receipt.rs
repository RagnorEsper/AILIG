//! Canonical self-contained receipt for recovery simulation plan persistence.
use crate::{
    MutationRecoverySimulationPlanJournal, MutationRecoverySimulationReceiptJournal,
    canonical_hash, plan_mutation_recovery_simulation, validate,
};
use serde_json::{Value, json};
use std::path::Path;

pub fn build_mutation_recovery_simulation_receipt(
    plan: &Value,
    created: bool,
) -> Result<Value, String> {
    validate("mutation-recovery-simulation-plan", plan)?;
    let mut receipt = json!({"schema":"ailig.mutation-recovery-simulation-receipt/0.1","plan":plan,"created":created,"persisted":true,"apply":false,"changed":false});
    receipt["receipt_sha256"] = Value::String(canonical_hash(&receipt)?);
    validate("mutation-recovery-simulation-receipt", &receipt)?;
    Ok(receipt)
}
pub fn persist_mutation_recovery_simulation_with_receipt(
    root: impl AsRef<Path>,
    decision: &Value,
) -> Result<Value, String> {
    let base = root.as_ref();
    let plan = plan_mutation_recovery_simulation(decision)?;
    let created = MutationRecoverySimulationPlanJournal::new(base)?.record(&plan)?;
    let receipt = build_mutation_recovery_simulation_receipt(&plan, created)?;
    MutationRecoverySimulationReceiptJournal::new(base)?.record(&receipt)?;
    Ok(receipt)
}
