//! Observational reconstruction and durable transcript receipt transaction.
use crate::{
    MutationCommitJournal, MutationStateJournal, MutationTranscriptJournal,
    MutationTranscriptReceiptJournal, SimulatedMutationArtifacts,
    build_simulated_mutation_transcript, canonical_hash, validate,
};
use serde_json::{Value, json};
use std::path::Path;

pub fn persist_simulated_mutation_transcript_from_journals(
    root: impl AsRef<Path>,
    plan: &Value,
    read_effect: &Value,
    evidence: &Value,
    recorded_at: u64,
) -> Result<Value, String> {
    validate("mutation-plan", plan)?;
    validate("read-effect", read_effect)?;
    validate("mutation-precondition-evidence", evidence)?;
    let states =
        MutationStateJournal::new(&root)?.load(plan["plan_sha256"].as_str().expect("hash"))?;
    if states.len() != 3 {
        return Err("mutation transcript requires exactly three durable states".into());
    }
    let (intent, outcome) = MutationCommitJournal::new(&root)?
        .resolved_for_plan(plan["plan_sha256"].as_str().expect("hash"))?;
    let transcript = build_simulated_mutation_transcript(SimulatedMutationArtifacts {
        plan,
        planned: &states[0],
        approved: &states[1],
        read_effect,
        evidence,
        ready: &states[2],
        intent: &intent,
        outcome: &outcome,
    })?;
    let created = MutationTranscriptJournal::new(&root)?.record(&transcript)?;
    let mut receipt = json!({"schema":"ailig.mutation-transcript-receipt/0.1","plan_sha256":plan["plan_sha256"],"transcript_sha256":transcript["transcript_sha256"],"recorded_at":recorded_at,"persisted":true,"created":created,"apply":false,"changed":false});
    receipt["receipt_sha256"] = Value::String(canonical_hash(&receipt)?);
    validate("mutation-transcript-receipt", &receipt)?;
    MutationTranscriptReceiptJournal::new(&root)?.record(&receipt)?;
    Ok(receipt)
}
