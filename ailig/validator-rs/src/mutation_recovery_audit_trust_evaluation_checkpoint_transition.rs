//! Explicit append-only transition between complete trust evaluation checkpoints.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
use std::collections::BTreeSet;
pub fn build_mutation_recovery_audit_trust_evaluation_checkpoint_transition(
    previous: &Value,
    current: &Value,
) -> Result<Value, String> {
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint",
        previous,
    )?;
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint",
        current,
    )?;
    let previous_ids = previous["inventory"]["entries"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item["binding_sha256"].as_str().unwrap())
        .collect::<BTreeSet<_>>();
    let current_ids = current["inventory"]["entries"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item["binding_sha256"].as_str().unwrap())
        .collect::<BTreeSet<_>>();
    let added = current_ids
        .difference(&previous_ids)
        .copied()
        .collect::<Vec<_>>();
    let mut transition = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-transition/0.1","previous_checkpoint":previous,"current_checkpoint":current,"added_binding_sha256":added,"append_only":true,"changed":true,"read_only":true});
    transition["transition_sha256"] = Value::String(canonical_hash(&transition)?);
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-transition",
        &transition,
    )?;
    Ok(transition)
}
