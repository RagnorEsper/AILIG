//! Canonical end-to-end transcript for a fully simulated mutation.
use crate::{canonical_hash, validate};
use serde_json::{Value, json};
pub struct SimulatedMutationArtifacts<'a> {
    pub plan: &'a Value,
    pub planned: &'a Value,
    pub approved: &'a Value,
    pub read_effect: &'a Value,
    pub evidence: &'a Value,
    pub ready: &'a Value,
    pub intent: &'a Value,
    pub outcome: &'a Value,
}
pub fn build_simulated_mutation_transcript(
    artifacts: SimulatedMutationArtifacts<'_>,
) -> Result<Value, String> {
    let SimulatedMutationArtifacts {
        plan,
        planned,
        approved,
        read_effect,
        evidence,
        ready,
        intent,
        outcome,
    } = artifacts;
    validate("mutation-plan", plan)?;
    for state in [planned, approved, ready] {
        validate("mutation-state", state)?
    }
    validate("read-effect", read_effect)?;
    validate("mutation-precondition-evidence", evidence)?;
    validate("mutation-commit-intent", intent)?;
    validate("mutation-commit-outcome", outcome)?;
    if [
        planned["state"].as_str(),
        approved["state"].as_str(),
        ready["state"].as_str(),
    ] != [Some("planned"), Some("approved"), Some("commit-ready")]
        || approved["predecessor_sha256"] != planned["state_sha256"]
        || ready["predecessor_sha256"] != approved["state_sha256"]
    {
        return Err("mutation state chain mismatch".into());
    }
    for artifact in [planned, approved, ready, evidence, intent] {
        if artifact["plan_sha256"] != plan["plan_sha256"] {
            return Err("mutation transcript plan mismatch".into());
        }
    }
    if read_effect["effect_sha256"] != evidence["read_effect_sha256"]
        || evidence["evidence_sha256"] != ready["authority_sha256"]
        || ready["state_sha256"] != intent["state_sha256"]
        || intent["intent_sha256"] != outcome["intent_sha256"]
        || outcome["status"] != "simulated"
        || outcome["changed"] != false
    {
        return Err("mutation transcript binding mismatch".into());
    }
    let events = json!([{"kind":"plan","sha256":plan["plan_sha256"]},{"kind":"state.planned","sha256":planned["state_sha256"]},{"kind":"state.approved","sha256":approved["state_sha256"]},{"kind":"read-effect","sha256":read_effect["effect_sha256"]},{"kind":"precondition-evidence","sha256":evidence["evidence_sha256"]},{"kind":"state.commit-ready","sha256":ready["state_sha256"]},{"kind":"commit-intent","sha256":intent["intent_sha256"]},{"kind":"commit-outcome","sha256":outcome["outcome_sha256"]}]);
    let mut transcript = json!({"schema":"ailig.mutation-transcript/0.1","plan_sha256":plan["plan_sha256"],"events":events,"result":"simulated","changed":false});
    transcript["transcript_sha256"] = Value::String(canonical_hash(&transcript)?);
    validate("mutation-transcript", &transcript)?;
    Ok(transcript)
}
