//! Canonical self-contained audit of persistence receipts for one simulation plan.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};

pub fn audit_mutation_recovery_simulation_receipts(
    plan_sha256: &str,
    receipts: &[Value],
) -> Result<Value, String> {
    if plan_sha256.len() != 64
        || !plan_sha256
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err("invalid recovery simulation plan identity".into());
    }
    for receipt in receipts {
        validate("mutation-recovery-simulation-receipt", receipt)?
    }
    let mut selected = receipts
        .iter()
        .filter(|receipt| receipt["plan"]["plan_sha256"] == plan_sha256)
        .cloned()
        .collect::<Vec<_>>();
    selected.sort_by_key(|receipt| receipt["receipt_sha256"].as_str().unwrap().to_owned());
    let created = selected
        .iter()
        .filter(|receipt| receipt["created"] == true)
        .count();
    let replayed = selected.len() - created;
    if created > 1 || replayed > 1 {
        return Err("ambiguous recovery simulation receipt history".into());
    }
    let (status, reason) = if created == 1 {
        (
            "verified",
            if replayed == 1 {
                "creation_and_replay"
            } else {
                "creation_only"
            },
        )
    } else {
        (
            "blocked",
            if replayed == 1 {
                "missing_creation"
            } else {
                "no_receipts"
            },
        )
    };
    let mut audit = json!({"schema":"ailig.mutation-recovery-simulation-audit/0.1","plan_sha256":plan_sha256,"status":status,"reason":reason,"receipts":selected,"read_only":true});
    audit["audit_sha256"] = Value::String(canonical_hash(&audit)?);
    validate("mutation-recovery-simulation-audit", &audit)?;
    Ok(audit)
}
pub fn persist_mutation_recovery_simulation_audit(
    root: impl AsRef<std::path::Path>,
    plan_sha256: &str,
) -> Result<Value, String> {
    let base = root.as_ref();
    let receipts = crate::MutationRecoverySimulationReceiptJournal::new(base)?.recover()?;
    let audit = audit_mutation_recovery_simulation_receipts(plan_sha256, &receipts)?;
    crate::MutationRecoverySimulationAuditJournal::new(base)?.record(&audit)?;
    Ok(audit)
}
