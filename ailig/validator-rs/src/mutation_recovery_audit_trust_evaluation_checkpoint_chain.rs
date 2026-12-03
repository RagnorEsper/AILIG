//! Canonical chain between explicitly selected trust evaluation checkpoints.
use crate::{
    MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal, canonical_hash, validate,
};
use serde_json::{Value, json};
use std::{
    collections::{BTreeMap, BTreeSet},
    path::Path,
};
pub fn derive_mutation_recovery_audit_trust_evaluation_checkpoint_chain(
    root: impl AsRef<Path>,
    genesis: &str,
    target: &str,
) -> Result<Value, String> {
    let transitions =
        MutationRecoveryAuditTrustEvaluationCheckpointTransitionJournal::new(root)?.recover()?;
    let by_previous = transitions
        .iter()
        .map(|item| {
            (
                item["previous_checkpoint"]["checkpoint_sha256"]
                    .as_str()
                    .unwrap(),
                item,
            )
        })
        .collect::<BTreeMap<_, _>>();
    let mut selected = vec![];
    let mut path = vec![genesis];
    let mut seen = BTreeSet::new();
    let mut cursor = genesis;
    while cursor != target {
        if !seen.insert(cursor) {
            return Err("checkpoint transition cycle detected".into());
        }
        let transition = by_previous
            .get(cursor)
            .ok_or("checkpoint target is unreachable from explicit genesis")?;
        selected.push((*transition).clone());
        cursor = transition["current_checkpoint"]["checkpoint_sha256"]
            .as_str()
            .unwrap();
        if seen.contains(cursor) {
            return Err("checkpoint transition cycle detected".into());
        }
        path.push(cursor)
    }
    let length = selected.len();
    let mut chain = json!({"schema":"ailig.mutation-recovery-audit-trust-evaluation-checkpoint-chain/0.1","genesis_checkpoint_sha256":genesis,"target_checkpoint_sha256":target,"transitions":selected,"checkpoint_path":path,"length":length,"reachable":true,"read_only":true});
    chain["chain_sha256"] = Value::String(canonical_hash(&chain)?);
    validate(
        "mutation-recovery-audit-trust-evaluation-checkpoint-chain",
        &chain,
    )?;
    Ok(chain)
}
